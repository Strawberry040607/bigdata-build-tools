<template>
  <el-dialog :modelValue="visible" @update:modelValue="$emit('update:visible', $event)"
    title="任务执行详情" width="800px" :close-on-click-modal="false" @open="onOpen" @close="onClose">
    <div v-if="task" class="task-detail">
      <!-- 顶部状态栏 -->
      <div class="task-header">
        <div class="task-meta">
          <el-tag :type="getTaskStatusType(liveTask.status)" size="large" effect="dark">
            {{ getTaskStatusText(liveTask.status) }}
          </el-tag>
          <span class="task-info">
            <b>{{ hostName }}</b> &middot; {{ formatTaskType(liveTask.task_type) }} &middot; 任务 #{{ liveTask.id }}
          </span>
        </div>
        <el-progress
          :percentage="liveTask.progress"
          :status="progressStatus"
          :stroke-width="20"
          :text-inside="true"
          style="flex: 1; min-width: 200px;"
        />
      </div>

      <!-- 实时终端日志 -->
      <div class="terminal-section">
        <div class="terminal-header">
          <span class="terminal-title">
            <span class="dot" :class="isRunning ? 'dot-live' : 'dot-done'"></span>
            执行日志
          </span>
          <span v-if="isRunning" class="live-badge">LIVE</span>
        </div>
        <div class="terminal" ref="terminalRef">
          <div v-if="!liveTask.output && !liveTask.error && isWaiting" class="terminal-waiting">
            <el-icon class="is-loading"><Loading /></el-icon>
            等待 Agent 开始执行...
          </div>
          <pre v-if="liveTask.output" class="terminal-output">{{ liveTask.output }}</pre>
          <div v-if="liveTask.error" class="terminal-error">
            <div class="error-label">错误信息</div>
            <pre>{{ liveTask.error }}</pre>
          </div>
        </div>
      </div>

      <!-- 参数详情折叠 -->
      <el-collapse>
        <el-collapse-item title="任务参数">
          <pre class="params-pre">{{ formatParamsDetail(liveTask.params) }}</pre>
        </el-collapse-item>
        <el-collapse-item title="时间信息">
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="创建时间">{{ formatDate(liveTask.created_at) }}</el-descriptions-item>
            <el-descriptions-item label="下发时间">{{ formatDate(liveTask.dispatched_at) }}</el-descriptions-item>
            <el-descriptions-item label="开始时间">{{ formatDate(liveTask.started_at) }}</el-descriptions-item>
            <el-descriptions-item label="完成时间">{{ formatDate(liveTask.finished_at) }}</el-descriptions-item>
          </el-descriptions>
        </el-collapse-item>
      </el-collapse>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { Loading } from '@element-plus/icons-vue'
import { formatDate, getTaskStatusType, getTaskStatusText } from '../../composables/useFormatters'
import { agentApi, wsApi } from '../../api'

const props = defineProps({
  visible: { type: Boolean, default: false },
  task: { type: Object, default: null },
  hostName: { type: String, default: '' }
})

defineEmits(['update:visible'])

const terminalRef = ref(null)
const liveTask = ref({})
let unsubscribe = null
let pollTimer = null

const isRunning = computed(() => ['running', 'dispatched', 'cancelling'].includes(liveTask.value.status))
const isWaiting = computed(() => ['pending', 'dispatched'].includes(liveTask.value.status))
const progressStatus = computed(() => {
  if (liveTask.value.status === 'success') return 'success'
  if (liveTask.value.status === 'failed') return 'exception'
  if (liveTask.value.status === 'cancelled') return 'warning'
  return undefined
})

const formatTaskType = (type) => ({ install_jdk: 'JDK 安装', uninstall_jdk: 'JDK 卸载' })[type] || type
const formatParamsDetail = (s) => { if (!s) return '-'; try { return JSON.stringify(JSON.parse(s), null, 2) } catch { return s } }

// Auto-scroll terminal to bottom
const scrollToBottom = () => {
  nextTick(() => {
    if (terminalRef.value) {
      terminalRef.value.scrollTop = terminalRef.value.scrollHeight
    }
  })
}

// WebSocket handler for live updates
const handleWsMessage = (data) => {
  if (data.type === 'task_update' && data.data?.id === liveTask.value.id) {
    liveTask.value = { ...liveTask.value, ...data.data }
    scrollToBottom()
  }
  // Handle real-time log lines from Go Agent
  if (data.type === 'task_log' && data.data?.task_id === liveTask.value.id) {
    const line = data.data.line
    liveTask.value = {
      ...liveTask.value,
      output: (liveTask.value.output || '') + '\n' + line
    }
    scrollToBottom()
  }
}

// Poll for updates as backup (every 3s while running)
const startPolling = () => {
  stopPolling()
  pollTimer = setInterval(async () => {
    if (!liveTask.value.id) return
    if (['success', 'failed', 'cancelled'].includes(liveTask.value.status)) {
      stopPolling()
      return
    }
    try {
      const data = await agentApi.getTaskDetail(liveTask.value.id)
      liveTask.value = { ...liveTask.value, ...data }
      scrollToBottom()
    } catch { /* ignore */ }
  }, 3000)
}

const stopPolling = () => {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

const onOpen = () => {
  if (props.task) {
    liveTask.value = { ...props.task }
    // Subscribe to WebSocket updates
    wsApi.connect()
    unsubscribe = wsApi.subscribe(handleWsMessage)
    // Start polling as backup
    startPolling()
    scrollToBottom()
  }
}

const onClose = () => {
  if (unsubscribe) { unsubscribe(); unsubscribe = null }
  stopPolling()
}

// If task prop changes externally, update liveTask
watch(() => props.task, (newTask) => {
  if (newTask && props.visible) {
    liveTask.value = { ...newTask }
    scrollToBottom()
  }
}, { deep: true })
</script>

<style scoped>
.task-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.task-header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 12px 16px;
  background: #f5f7fa;
  border-radius: 8px;
}

.task-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
}

.task-info {
  font-size: 13px;
  color: #606266;
}

.terminal-section {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  overflow: hidden;
}

.terminal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 14px;
  background: #1d1e1f;
  color: #e0e0e0;
  font-size: 13px;
}

.terminal-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #909399;
}

.dot-live {
  background: #67C23A;
  animation: pulse 1.5s infinite;
}

.dot-done {
  background: #909399;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.live-badge {
  background: #F56C6C;
  color: white;
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: bold;
  animation: pulse 1.5s infinite;
}

.terminal {
  background: #1e1e1e;
  color: #d4d4d4;
  padding: 14px;
  min-height: 250px;
  max-height: 400px;
  overflow-y: auto;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
}

.terminal-waiting {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #909399;
  padding: 20px 0;
}

.terminal-output {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: #a8db8f;
}

.terminal-error {
  margin-top: 12px;
  padding: 10px;
  background: rgba(245, 108, 108, 0.1);
  border-left: 3px solid #F56C6C;
  border-radius: 0 4px 4px 0;
}

.terminal-error .error-label {
  color: #F56C6C;
  font-weight: bold;
  margin-bottom: 4px;
  font-size: 12px;
}

.terminal-error pre {
  margin: 0;
  color: #f78989;
  white-space: pre-wrap;
  word-break: break-word;
}

/* Scrollbar for terminal */
.terminal::-webkit-scrollbar {
  width: 6px;
}
.terminal::-webkit-scrollbar-track {
  background: #2d2d2d;
}
.terminal::-webkit-scrollbar-thumb {
  background: #555;
  border-radius: 3px;
}

.params-pre {
  background: #f5f7fa;
  padding: 10px;
  border-radius: 4px;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 12px;
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
