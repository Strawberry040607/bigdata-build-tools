package main

import (
	"bufio"
	"context"
	"fmt"
	"log"
	"os"
	"os/exec"
	"strings"
	"sync"
)

// TaskRunner manages concurrent task execution with cancellation
type TaskRunner struct {
	client  *AgentClient
	tasks   map[int]context.CancelFunc // task_id -> cancel function
	mu      sync.Mutex
}

// NewTaskRunner creates a new task runner
func NewTaskRunner(client *AgentClient) *TaskRunner {
	return &TaskRunner{
		client: client,
		tasks:  make(map[int]context.CancelFunc),
	}
}

// Start begins listening for new tasks and cancel commands
func (r *TaskRunner) Start() {
	go r.listenTasks()
	go r.listenCancels()
}

func (r *TaskRunner) listenTasks() {
	for task := range r.client.taskCh {
		go r.executeTask(task)
	}
}

func (r *TaskRunner) listenCancels() {
	for cancel := range r.client.cancelCh {
		r.cancelTask(cancel.TaskID)
	}
}

// cancelTask cancels a running task by ID
func (r *TaskRunner) cancelTask(taskID int) {
	r.mu.Lock()
	cancelFn, exists := r.tasks[taskID]
	r.mu.Unlock()

	if !exists {
		log.Printf("[TASK] 任务 %d 未在运行中, 无法取消", taskID)
		return
	}

	log.Printf("[TASK] 正在取消任务 %d...", taskID)
	cancelFn() // This sends SIGKILL to the process group
}

// executeTask runs a task with full lifecycle management
func (r *TaskRunner) executeTask(task TaskInfo) {
	ctx, cancel := context.WithCancel(context.Background())

	// Register cancel function
	r.mu.Lock()
	r.tasks[task.TaskID] = cancel
	r.mu.Unlock()

	// Cleanup when done
	defer func() {
		cancel()
		r.mu.Lock()
		delete(r.tasks, task.TaskID)
		r.mu.Unlock()
	}()

	log.Printf("[TASK] 开始执行任务 %d: %s", task.TaskID, task.TaskType)

	switch task.TaskType {
	case "execute_script":
		r.executeScript(ctx, task)
	default:
		r.reportStatus(task.TaskID, "failed", 0, "", fmt.Sprintf("未知的任务类型: %s", task.TaskType))
	}
}

// reportStatus sends a task status update
func (r *TaskRunner) reportStatus(taskID int, status string, progress int, output, errMsg string) {
	r.client.SendTaskStatus(TaskStatusReport{
		TaskID:   taskID,
		Status:   status,
		Progress: progress,
		Output:   output,
		Error:    errMsg,
	})
}

// reportCancelled reports a task as cancelled
func (r *TaskRunner) reportCancelled(taskID int) {
	log.Printf("[TASK] 任务 %d 已取消", taskID)
	r.client.SendTaskStatus(TaskStatusReport{
		TaskID:   taskID,
		Status:   "cancelled",
		Progress: 0,
		Output:   "任务已被用户取消",
	})
}

// executeScript 通用脚本执行器
// 从 task.Params["script"] 获取 bash 脚本内容，写入临时文件执行
// 解析输出中的特殊标记:
//   - [PROGRESS:50]  -> 上报进度 50%
//   - [STATUS:success] / [STATUS:failed] -> 上报最终状态
//   - 其余行作为日志回传
func (r *TaskRunner) executeScript(ctx context.Context, task TaskInfo) {
	taskID := task.TaskID
	script, _ := task.Params["script"].(string)

	if script == "" {
		r.reportStatus(taskID, "failed", 0, "", "脚本内容为空")
		return
	}

	// 写入临时脚本文件
	scriptPath := fmt.Sprintf("/tmp/cluster_task_%d.sh", taskID)
	if err := os.WriteFile(scriptPath, []byte(script), 0755); err != nil {
		r.reportStatus(taskID, "failed", 0, "", "写入脚本文件失败: "+err.Error())
		return
	}
	defer os.Remove(scriptPath)

	r.reportStatus(taskID, "running", 1, "开始执行脚本...", "")

	// 用 bash 执行脚本
	cmd := exec.CommandContext(ctx, "bash", scriptPath)
	cmd.Env = os.Environ()

	stdout, err := cmd.StdoutPipe()
	if err != nil {
		r.reportStatus(taskID, "failed", 0, "", "创建 stdout 管道失败: "+err.Error())
		return
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		r.reportStatus(taskID, "failed", 0, "", "创建 stderr 管道失败: "+err.Error())
		return
	}

	if err := cmd.Start(); err != nil {
		r.reportStatus(taskID, "failed", 0, "", "启动脚本失败: "+err.Error())
		return
	}

	// 最终状态，默认根据退出码判断
	finalStatus := ""
	lastProgress := 1

	// 使用 WaitGroup 确保所有输出读完后再发送最终状态
	var wg sync.WaitGroup
	wg.Add(2)

	// 读取 stdout，解析标记
	go func() {
		defer wg.Done()
		scanner := bufio.NewScanner(stdout)
		// 加大 buffer 防止长行截断
		scanner.Buffer(make([]byte, 0, 256*1024), 256*1024)
		for scanner.Scan() {
			line := scanner.Text()

			// 解析 [PROGRESS:xx] 标记
			if strings.Contains(line, "[PROGRESS:") {
				pct := r.parseProgress(line)
				if pct > 0 {
					lastProgress = pct
					r.reportStatus(taskID, "running", pct, line, "")
					continue
				}
			}

			// 解析 [STATUS:xxx] 标记
			if strings.Contains(line, "[STATUS:") {
				if strings.Contains(line, "[STATUS:success]") {
					finalStatus = "success"
				} else if strings.Contains(line, "[STATUS:failed]") {
					finalStatus = "failed"
				}
				continue
			}

			// 普通日志行
			r.client.SendTaskLog(taskID, line)
		}
	}()

	// 读取 stderr
	go func() {
		defer wg.Done()
		scanner := bufio.NewScanner(stderr)
		scanner.Buffer(make([]byte, 0, 256*1024), 256*1024)
		for scanner.Scan() {
			line := scanner.Text()
			r.client.SendTaskLog(taskID, "[stderr] "+line)
		}
	}()

	// 等待执行完毕
	waitErr := cmd.Wait()

	// 等待 stdout/stderr goroutine 全部读完再发终态，防止日志丢失
	wg.Wait()

	// 判断最终状态
	if ctx.Err() != nil {
		r.reportCancelled(taskID)
		return
	}

	if finalStatus == "" {
		// 脚本没有输出 [STATUS:xxx]，根据退出码判断
		if waitErr != nil {
			finalStatus = "failed"
		} else {
			finalStatus = "success"
		}
	}

	if finalStatus == "success" {
		r.reportStatus(taskID, "success", 100, "", "")
	} else {
		errMsg := ""
		if waitErr != nil {
			errMsg = "脚本执行失败: " + waitErr.Error()
		} else {
			errMsg = "脚本报告执行失败"
		}
		r.reportStatus(taskID, "failed", lastProgress, "", errMsg)
	}
}

// parseProgress 从行中解析 [PROGRESS:xx] 标记，返回进度值
func (r *TaskRunner) parseProgress(line string) int {
	idx := strings.Index(line, "[PROGRESS:")
	if idx < 0 {
		return 0
	}
	rest := line[idx+10:]
	endIdx := strings.Index(rest, "]")
	if endIdx < 0 {
		return 0
	}
	numStr := rest[:endIdx]
	var pct int
	fmt.Sscanf(numStr, "%d", &pct)
	if pct < 0 {
		pct = 0
	}
	if pct > 100 {
		pct = 100
	}
	return pct
}
