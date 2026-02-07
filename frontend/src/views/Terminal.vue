<template>
  <div class="terminal-page">
    <!-- 工具栏 -->
    <div class="toolbar">
      <el-select v-model="selectedHostId" placeholder="选择主机" style="width:260px" :disabled="connected">
        <el-option v-for="h in onlineHosts" :key="h.id" :label="`${h.name} (${h.hostname})`" :value="h.id" />
      </el-select>
      <el-button v-if="!connected" type="primary" :disabled="!selectedHostId" :loading="connecting" @click="connect">
        <el-icon><Connection /></el-icon> 连接
      </el-button>
      <el-button v-else type="danger" @click="disconnect">
        <el-icon><SwitchButton /></el-icon> 断开
      </el-button>
      <span v-if="connected" class="status-tag">
        <el-tag type="success" size="small" effect="dark">已连接</el-tag>
      </span>
      <span v-if="!connected && selectedHostId" class="status-tag">
        <el-tag type="info" size="small">未连接</el-tag>
      </span>
    </div>

    <!-- 终端容器 -->
    <div class="terminal-container" :class="{ 'no-connection': !connected }">
      <div v-if="!connected && !termMounted" class="placeholder">
        <el-icon :size="48"><Monitor /></el-icon>
        <p>选择主机并点击"连接"打开终端</p>
      </div>
      <div ref="terminalRef" v-show="termMounted" class="xterm-mount"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Connection, SwitchButton, Monitor } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { hostApi } from '../api'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import 'xterm/css/xterm.css'

const route = useRoute()
const hosts = ref([])
const selectedHostId = ref(null)
const connected = ref(false)
const connecting = ref(false)
const termMounted = ref(false)
const terminalRef = ref(null)

let term = null
let fitAddon = null
let ws = null

const onlineHosts = computed(() => hosts.value.filter(h => h.status === 'online'))

const loadHosts = async () => {
  try { hosts.value = await hostApi.list() } catch { /* */ }
}

const connect = async () => {
  if (!selectedHostId.value) return
  connecting.value = true

  // 创建 xterm 实例
  await nextTick()

  term = new Terminal({
    cursorBlink: true,
    fontSize: 14,
    fontFamily: "'Cascadia Code', 'Consolas', 'Monaco', monospace",
    theme: {
      background: '#1e1e1e',
      foreground: '#d4d4d4',
      cursor: '#d4d4d4',
      selectionBackground: '#264f78',
    },
    scrollback: 5000,
  })
  fitAddon = new FitAddon()
  term.loadAddon(fitAddon)

  // 挂载到 xterm 容器
  termMounted.value = true
  await nextTick()
  term.open(terminalRef.value)
  fitAddon.fit()

  // 建立 WebSocket
  const token = localStorage.getItem('token')
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const wsUrl = `${protocol}//${window.location.host}/api/terminal/ws?host_id=${selectedHostId.value}&token=${encodeURIComponent(token)}`

  ws = new WebSocket(wsUrl)

  ws.onopen = () => {
    connected.value = true
    connecting.value = false
    // 发送初始尺寸
    const dims = fitAddon.proposeDimensions()
    if (dims) {
      ws.send(JSON.stringify({ type: 'resize', cols: dims.cols, rows: dims.rows }))
    }
  }

  ws.onmessage = (event) => {
    term.write(event.data)
  }

  ws.onerror = () => {
    ElMessage.error('终端连接失败')
    connecting.value = false
  }

  ws.onclose = (event) => {
    connected.value = false
    connecting.value = false
    if (term) {
      term.write('\r\n\x1b[33m连接已断开\x1b[0m\r\n')
    }
  }

  // 用户输入 -> WebSocket
  term.onData((data) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(data)
    }
  })
}

const disconnect = () => {
  if (ws) {
    ws.close()
    ws = null
  }
  if (term) {
    term.dispose()
    term = null
    fitAddon = null
  }
  connected.value = false
  termMounted.value = false
}

// 窗口 resize -> 终端 resize
const handleResize = () => {
  if (fitAddon && term) {
    fitAddon.fit()
    if (ws && ws.readyState === WebSocket.OPEN) {
      const dims = fitAddon.proposeDimensions()
      if (dims) {
        ws.send(JSON.stringify({ type: 'resize', cols: dims.cols, rows: dims.rows }))
      }
    }
  }
}

onMounted(async () => {
  await loadHosts()
  window.addEventListener('resize', handleResize)

  // 从 URL 参数自动选择主机
  const hostIdFromQuery = route.query.host_id
  if (hostIdFromQuery) {
    selectedHostId.value = parseInt(hostIdFromQuery)
    await nextTick()
    if (selectedHostId.value && onlineHosts.value.find(h => h.id === selectedHostId.value)) {
      connect()
    }
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  disconnect()
  if (term) {
    term.dispose()
    term = null
  }
})
</script>

<style scoped>
.terminal-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 100px);
  gap: 12px;
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
.status-tag {
  margin-left: 4px;
}
.terminal-container {
  flex: 1;
  background: #1e1e1e;
  border-radius: 8px;
  padding: 8px;
  overflow: hidden;
  min-height: 300px;
}
.terminal-container.no-connection {
  display: flex;
  align-items: center;
  justify-content: center;
}
.xterm-mount {
  width: 100%;
  height: 100%;
}
.placeholder {
  text-align: center;
  color: #666;
}
.placeholder p {
  margin-top: 12px;
  font-size: 14px;
}
</style>
