package main

// ==================== WebSocket Messages ====================

// WsMessage is the envelope for all WebSocket communication
type WsMessage struct {
	Type string      `json:"type"`
	Data interface{} `json:"data,omitempty"`
}

// ==================== Registration ====================

type RegisterRequest struct {
	Hostname     string            `json:"hostname"`
	IPAddresses  []string          `json:"ip_addresses"`
	OSInfo       map[string]string `json:"os_info"`
	CPUCores     int               `json:"cpu_cores"`
	MemoryTotal  int               `json:"memory_total"`
	DiskTotal    int               `json:"disk_total"`
	AgentVersion string            `json:"agent_version"`
}

type RegisterResponse struct {
	Success    bool   `json:"success"`
	Message    string `json:"message"`
	HostID     int    `json:"host_id,omitempty"`
	AgentToken string `json:"agent_token,omitempty"`
}

// ==================== Heartbeat ====================

type HeartbeatData struct {
	CPUUsage          int                `json:"cpu_usage"`
	MemoryUsed        int                `json:"memory_used"`
	MemoryTotal       int                `json:"memory_total"`
	DiskUsed          int                `json:"disk_used"`
	DiskTotal         int                `json:"disk_total"`
	LoadAvg           string             `json:"load_avg"`
	Uptime            string             `json:"uptime"`
	IPAddresses       []string           `json:"ip_addresses"`
	CPUCores          int                `json:"cpu_cores"`
	DetectedSoftware  []DetectedSoftware `json:"detected_software,omitempty"`
}

// DetectedSoftware represents software detected on the host
type DetectedSoftware struct {
	Type        string `json:"type"`         // "jdk", "hadoop"
	Name        string `json:"name"`         // "OpenJDK 17.0.2"
	Version     string `json:"version"`      // "17.0.2"
	InstallPath string `json:"install_path"` // "/opt/module/jdk/jdk-17.0.2"
	EnvVar      string `json:"env_var"`      // JAVA_HOME or HADOOP_HOME value
	Status      string `json:"status"`       // "running" / "stopped" / "" (no service)
}

// ==================== Tasks ====================

type TaskInfo struct {
	TaskID   int               `json:"task_id"`
	TaskType string            `json:"task_type"`
	Params   map[string]interface{} `json:"params"`
}

type TaskStatusReport struct {
	TaskID   int    `json:"task_id"`
	Status   string `json:"status"`   // running, success, failed, cancelled
	Progress int    `json:"progress"` // 0-100
	Output   string `json:"output"`
	Error    string `json:"error,omitempty"`
}

// CancelTask is sent by server to cancel a running task
type CancelTask struct {
	TaskID int `json:"task_id"`
}
