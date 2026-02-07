package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/url"
	"sync"
	"time"

	"github.com/gorilla/websocket"
)

// AgentClient manages the WebSocket connection to the server
type AgentClient struct {
	serverURL string
	token     string
	conn      *websocket.Conn
	mu        sync.Mutex

	// Channels
	sendCh    chan []byte
	taskCh    chan TaskInfo    // incoming new tasks
	cancelCh  chan CancelTask  // incoming cancel commands
	done      chan struct{}

	// Reconnection
	connected bool
	onConnect func() // callback when connected

	// Terminal
	terminalMgr *TerminalManager
}

// NewAgentClient creates a new WebSocket client
func NewAgentClient(serverURL, token string) *AgentClient {
	return &AgentClient{
		serverURL: serverURL,
		token:     token,
		sendCh:    make(chan []byte, 512),
		taskCh:    make(chan TaskInfo, 16),
		cancelCh:  make(chan CancelTask, 16),
		done:      make(chan struct{}),
	}
}

// Connect establishes the WebSocket connection with auto-reconnect
func (c *AgentClient) Connect() {
	go c.connectLoop()
}

func (c *AgentClient) connectLoop() {
	backoff := time.Second * 2
	maxBackoff := time.Second * 60

	for {
		select {
		case <-c.done:
			return
		default:
		}

		err := c.dial()
		if err != nil {
			log.Printf("[WS] 连接失败: %v, %v 后重试...", err, backoff)
			time.Sleep(backoff)
			backoff *= 2
			if backoff > maxBackoff {
				backoff = maxBackoff
			}
			continue
		}

		// Connected - reset backoff
		backoff = time.Second * 2
		log.Printf("[WS] 已连接到服务器")
		c.mu.Lock()
		c.connected = true
		c.mu.Unlock()

		if c.onConnect != nil {
			c.onConnect()
		}

		// Run read/write pumps - blocks until disconnect
		c.runPumps()

		c.mu.Lock()
		c.connected = false
		c.mu.Unlock()
		log.Printf("[WS] 连接断开, 准备重连...")
	}
}

func (c *AgentClient) dial() error {
	// Build WebSocket URL: ws://server/api/agent/ws/agent?token=xxx
	u, err := url.Parse(c.serverURL)
	if err != nil {
		return fmt.Errorf("无效的服务器地址: %w", err)
	}

	scheme := "ws"
	if u.Scheme == "https" {
		scheme = "wss"
	}

	wsURL := fmt.Sprintf("%s://%s/api/agent/ws/agent?token=%s", scheme, u.Host, c.token)

	conn, _, err := websocket.DefaultDialer.Dial(wsURL, nil)
	if err != nil {
		return err
	}

	c.mu.Lock()
	c.conn = conn
	c.mu.Unlock()

	return nil
}

func (c *AgentClient) runPumps() {
	var wg sync.WaitGroup
	pumpDone := make(chan struct{})

	wg.Add(2)
	go func() { defer wg.Done(); c.readPump(pumpDone) }()
	go func() { defer wg.Done(); c.writePump(pumpDone) }()

	wg.Wait()
}

// readPump reads messages from the server
func (c *AgentClient) readPump(pumpDone chan struct{}) {
	defer func() {
		close(pumpDone)
		c.mu.Lock()
		if c.conn != nil {
			c.conn.Close()
		}
		c.mu.Unlock()
	}()

	for {
		_, message, err := c.conn.ReadMessage()
		if err != nil {
			if websocket.IsUnexpectedCloseError(err, websocket.CloseGoingAway, websocket.CloseNormalClosure) {
				log.Printf("[WS] 读取错误: %v", err)
			}
			return
		}

		c.handleMessage(message)
	}
}

// writePump sends messages to the server
func (c *AgentClient) writePump(pumpDone chan struct{}) {
	ticker := time.NewTicker(30 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-pumpDone:
			return
		case <-c.done:
			return
		case msg := <-c.sendCh:
			c.mu.Lock()
			err := c.conn.WriteMessage(websocket.TextMessage, msg)
			c.mu.Unlock()
			if err != nil {
				log.Printf("[WS] 发送错误: %v", err)
				return
			}
		case <-ticker.C:
			// Send ping to keep connection alive
			c.mu.Lock()
			err := c.conn.WriteMessage(websocket.PingMessage, nil)
			c.mu.Unlock()
			if err != nil {
				return
			}
		}
	}
}

// handleMessage dispatches incoming messages
func (c *AgentClient) handleMessage(raw []byte) {
	var msg WsMessage
	if err := json.Unmarshal(raw, &msg); err != nil {
		log.Printf("[WS] 消息解析失败: %v", err)
		return
	}

	switch msg.Type {
	case "connected":
		log.Printf("[WS] 服务器确认连接")

	case "new_task":
		var task TaskInfo
		dataBytes, _ := json.Marshal(msg.Data)
		if err := json.Unmarshal(dataBytes, &task); err != nil {
			log.Printf("[WS] 任务解析失败: %v", err)
			return
		}
		log.Printf("[WS] 收到新任务: id=%d type=%s", task.TaskID, task.TaskType)
		c.taskCh <- task

	case "cancel_task":
		var cancel CancelTask
		dataBytes, _ := json.Marshal(msg.Data)
		if err := json.Unmarshal(dataBytes, &cancel); err != nil {
			log.Printf("[WS] 取消指令解析失败: %v", err)
			return
		}
		log.Printf("[WS] 收到取消指令: task_id=%d", cancel.TaskID)
		c.cancelCh <- cancel

	case "pong":
		// Server pong, ignore

	case "terminal_start", "terminal_input", "terminal_resize", "terminal_close":
		if c.terminalMgr != nil {
			dataBytes, _ := json.Marshal(msg.Data)
			c.terminalMgr.HandleMessage(msg.Type, dataBytes)
		}

	default:
		log.Printf("[WS] 未知消息类型: %s", msg.Type)
	}
}

// SendMessage sends a typed message to the server
func (c *AgentClient) SendMessage(msgType string, data interface{}) error {
	msg := WsMessage{Type: msgType, Data: data}
	raw, err := json.Marshal(msg)
	if err != nil {
		return err
	}

	select {
	case c.sendCh <- raw:
		return nil
	default:
		return fmt.Errorf("发送缓冲已满")
	}
}

// SendHeartbeat sends system metrics
func (c *AgentClient) SendHeartbeat(hb HeartbeatData) error {
	return c.SendMessage("heartbeat", hb)
}

// SendTaskStatus reports task execution status
func (c *AgentClient) SendTaskStatus(report TaskStatusReport) error {
	return c.SendMessage("task_status", report)
}

// SendTaskLog sends a log line for a task
func (c *AgentClient) SendTaskLog(taskID int, line string) error {
	return c.SendMessage("task_log", map[string]interface{}{
		"task_id": taskID,
		"line":    line,
	})
}

// IsConnected returns whether the client is currently connected
func (c *AgentClient) IsConnected() bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.connected
}

// Close shuts down the client
func (c *AgentClient) Close() {
	close(c.done)
	c.mu.Lock()
	if c.conn != nil {
		c.conn.WriteMessage(
			websocket.CloseMessage,
			websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""),
		)
		c.conn.Close()
	}
	c.mu.Unlock()
}
