package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

const agentVersion = "2.0.0"

func main() {
	// Parse command line args
	serverURL := flag.String("server", "", "服务器地址 (例如: http://192.168.1.100:8000)")
	flag.Parse()

	if *serverURL == "" {
		// Try to read from config file
		*serverURL = readConfig("SERVER_URL")
	}

	if *serverURL == "" {
		fmt.Println("用法: cluster-agent --server http://<SERVER_IP>:8000")
		os.Exit(1)
	}

	// Normalize URL
	if !strings.HasPrefix(*serverURL, "http") {
		*serverURL = "http://" + *serverURL + ":8000"
	}
	*serverURL = strings.TrimRight(*serverURL, "/")

	log.Printf("[AGENT] Cluster Agent v%s 启动", agentVersion)
	log.Printf("[AGENT] 服务器: %s", *serverURL)

	// Step 1: Register
	token := loadToken()
	if token == "" {
		log.Println("[AGENT] 未找到 Token, 开始注册...")
		var err error
		token, err = register(*serverURL)
		if err != nil {
			log.Fatalf("[AGENT] 注册失败: %v", err)
		}
		saveToken(token)
		log.Println("[AGENT] 注册成功!")
	} else {
		log.Println("[AGENT] 已加载 Token")
	}

	// Save config for future startups
	saveConfig(*serverURL)

	// Step 2: Create WebSocket client
	client := NewAgentClient(*serverURL, token)

	// Step 3: Create task runner
	runner := NewTaskRunner(client)
	runner.Start()

	// Step 3.5: Create terminal manager
	client.terminalMgr = NewTerminalManager(client)

	// Step 4: Start heartbeat goroutine
	client.onConnect = func() {
		// Send initial heartbeat immediately on connect
		hb := CollectHeartbeat()
		client.SendHeartbeat(hb)
	}

	go func() {
		ticker := time.NewTicker(10 * time.Second)
		defer ticker.Stop()
		for {
			<-ticker.C
			if client.IsConnected() {
				hb := CollectHeartbeat()
				if err := client.SendHeartbeat(hb); err != nil {
					log.Printf("[HEARTBEAT] 发送失败: %v", err)
				}
			}
		}
	}()

	// Step 5: Connect WebSocket (auto-reconnect)
	client.Connect()

	// Step 6: Wait for shutdown signal
	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, syscall.SIGINT, syscall.SIGTERM)
	sig := <-sigCh
	log.Printf("[AGENT] 收到信号 %v, 正在关闭...", sig)

	client.terminalMgr.CloseAll()
	client.Close()
	log.Println("[AGENT] Agent 已停止")
}

// register calls the HTTP registration endpoint
func register(serverURL string) (string, error) {
	hostname := GetHostname()
	ips := GetIPAddresses()
	osInfo := GetOSInfo()
	memTotal, _ := GetMemoryInfo()
	diskTotal, _ := GetDiskInfo()

	req := RegisterRequest{
		Hostname:     hostname,
		IPAddresses:  ips,
		OSInfo:       osInfo,
		CPUCores:     GetCPUCores(),
		MemoryTotal:  memTotal,
		DiskTotal:    diskTotal,
		AgentVersion: agentVersion,
	}

	body, err := json.Marshal(req)
	if err != nil {
		return "", fmt.Errorf("序列化失败: %w", err)
	}

	resp, err := http.Post(serverURL+"/api/agent/register", "application/json", bytes.NewReader(body))
	if err != nil {
		return "", fmt.Errorf("请求失败: %w", err)
	}
	defer resp.Body.Close()

	data, _ := io.ReadAll(resp.Body)

	var result RegisterResponse
	if err := json.Unmarshal(data, &result); err != nil {
		return "", fmt.Errorf("响应解析失败: %w (body: %s)", err, string(data))
	}

	if !result.Success {
		return "", fmt.Errorf("注册失败: %s", result.Message)
	}

	return result.AgentToken, nil
}

// ==================== Config / Token persistence ====================

func getDataDir() string {
	dir := "/opt/cluster-agent"
	os.MkdirAll(dir, 0755)
	return dir
}

func loadToken() string {
	data, err := os.ReadFile(filepath.Join(getDataDir(), ".agent_token"))
	if err != nil {
		return ""
	}
	return strings.TrimSpace(string(data))
}

func saveToken(token string) {
	path := filepath.Join(getDataDir(), ".agent_token")
	os.WriteFile(path, []byte(token), 0600)
}

func saveConfig(serverURL string) {
	path := filepath.Join(getDataDir(), "config.env")
	content := fmt.Sprintf("SERVER_URL=%s\nAGENT_VERSION=%s\n", serverURL, agentVersion)
	os.WriteFile(path, []byte(content), 0644)
}

func readConfig(key string) string {
	data, err := os.ReadFile(filepath.Join(getDataDir(), "config.env"))
	if err != nil {
		return ""
	}
	for _, line := range strings.Split(string(data), "\n") {
		parts := strings.SplitN(line, "=", 2)
		if len(parts) == 2 && parts[0] == key {
			return strings.TrimSpace(parts[1])
		}
	}
	return ""
}
