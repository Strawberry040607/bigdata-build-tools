package main

import (
	"encoding/json"
	"io"
	"log"
	"os"
	"os/exec"
	"sync"

	"github.com/creack/pty"
)

// TerminalManager manages PTY terminal sessions
type TerminalManager struct {
	client   *AgentClient
	sessions map[string]*termSession // session_id -> session
	mu       sync.Mutex
}

type termSession struct {
	id   string
	cmd  *exec.Cmd
	ptmx *os.File
	done chan struct{}
}

// NewTerminalManager creates a terminal manager
func NewTerminalManager(client *AgentClient) *TerminalManager {
	return &TerminalManager{
		client:   client,
		sessions: make(map[string]*termSession),
	}
}

// HandleMessage processes terminal-related WebSocket messages
func (tm *TerminalManager) HandleMessage(msgType string, data json.RawMessage) {
	switch msgType {
	case "terminal_start":
		tm.handleStart(data)
	case "terminal_input":
		tm.handleInput(data)
	case "terminal_resize":
		tm.handleResize(data)
	case "terminal_close":
		tm.handleClose(data)
	}
}

func (tm *TerminalManager) handleStart(data json.RawMessage) {
	var req struct {
		SessionID string `json:"session_id"`
		Cols      int    `json:"cols"`
		Rows      int    `json:"rows"`
	}
	if err := json.Unmarshal(data, &req); err != nil {
		log.Printf("[TERM] start 解析失败: %v", err)
		return
	}
	if req.SessionID == "" {
		return
	}
	if req.Cols <= 0 {
		req.Cols = 120
	}
	if req.Rows <= 0 {
		req.Rows = 30
	}

	// 关闭已有 session
	tm.closeSession(req.SessionID)

	// 启动 bash PTY
	cmd := exec.Command("/bin/bash", "-l")
	cmd.Env = append(os.Environ(), "TERM=xterm-256color")

	ptmx, err := pty.StartWithSize(cmd, &pty.Winsize{
		Cols: uint16(req.Cols),
		Rows: uint16(req.Rows),
	})
	if err != nil {
		log.Printf("[TERM] 启动 PTY 失败: %v", err)
		tm.client.SendMessage("terminal_output", map[string]interface{}{
			"session_id": req.SessionID,
			"data":       "\r\n\x1b[31mPTY 启动失败: " + err.Error() + "\x1b[0m\r\n",
		})
		return
	}

	sess := &termSession{
		id:   req.SessionID,
		cmd:  cmd,
		ptmx: ptmx,
		done: make(chan struct{}),
	}

	tm.mu.Lock()
	tm.sessions[req.SessionID] = sess
	tm.mu.Unlock()

	log.Printf("[TERM] 终端已启动 session=%s", req.SessionID)

	// 读 PTY 输出 -> 发 WebSocket
	go func() {
		defer func() {
			close(sess.done)
			tm.mu.Lock()
			delete(tm.sessions, req.SessionID)
			tm.mu.Unlock()

			cmd.Wait()
			ptmx.Close()

			// 通知前端终端关闭
			tm.client.SendMessage("terminal_closed", map[string]interface{}{
				"session_id": req.SessionID,
			})
			log.Printf("[TERM] 终端已关闭 session=%s", req.SessionID)
		}()

		buf := make([]byte, 8192)
		for {
			n, err := ptmx.Read(buf)
			if n > 0 {
				tm.client.SendMessage("terminal_output", map[string]interface{}{
					"session_id": req.SessionID,
					"data":       string(buf[:n]),
				})
			}
			if err != nil {
				if err != io.EOF {
					log.Printf("[TERM] 读取 PTY 错误: %v", err)
				}
				return
			}
		}
	}()
}

func (tm *TerminalManager) handleInput(data json.RawMessage) {
	var req struct {
		SessionID string `json:"session_id"`
		Data      string `json:"data"`
	}
	if err := json.Unmarshal(data, &req); err != nil {
		return
	}

	tm.mu.Lock()
	sess, ok := tm.sessions[req.SessionID]
	tm.mu.Unlock()

	if !ok {
		return
	}

	_, err := sess.ptmx.WriteString(req.Data)
	if err != nil {
		log.Printf("[TERM] 写入 PTY 错误: %v", err)
	}
}

func (tm *TerminalManager) handleResize(data json.RawMessage) {
	var req struct {
		SessionID string `json:"session_id"`
		Cols      int    `json:"cols"`
		Rows      int    `json:"rows"`
	}
	if err := json.Unmarshal(data, &req); err != nil {
		return
	}

	tm.mu.Lock()
	sess, ok := tm.sessions[req.SessionID]
	tm.mu.Unlock()

	if !ok {
		return
	}

	pty.Setsize(sess.ptmx, &pty.Winsize{
		Cols: uint16(req.Cols),
		Rows: uint16(req.Rows),
	})
}

func (tm *TerminalManager) handleClose(data json.RawMessage) {
	var req struct {
		SessionID string `json:"session_id"`
	}
	if err := json.Unmarshal(data, &req); err != nil {
		return
	}
	tm.closeSession(req.SessionID)
}

func (tm *TerminalManager) closeSession(sessionID string) {
	tm.mu.Lock()
	sess, ok := tm.sessions[sessionID]
	tm.mu.Unlock()

	if !ok {
		return
	}

	// 杀进程会触发 ptmx.Read 返回 EOF, goroutine 会自动清理
	if sess.cmd.Process != nil {
		sess.cmd.Process.Kill()
	}
}

// CloseAll closes all terminal sessions
func (tm *TerminalManager) CloseAll() {
	tm.mu.Lock()
	ids := make([]string, 0, len(tm.sessions))
	for id := range tm.sessions {
		ids = append(ids, id)
	}
	tm.mu.Unlock()

	for _, id := range ids {
		tm.closeSession(id)
	}
}
