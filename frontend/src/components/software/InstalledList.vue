<template>
  <el-card>
    <template #header>
      <div class="card-header">
        <span>已安装软件</span>
        <div style="display:flex;gap:8px;align-items:center;">
          <span style="font-size:12px;color:#909399;">
            上次检测: {{ lastDetectTime || '等待中...' }}
          </span>
          <el-button size="small" type="warning" plain @click="backfill">补录记录</el-button>
          <el-button size="small" @click="load"><el-icon><Refresh /></el-icon> 刷新</el-button>
        </div>
      </div>
    </template>
    <el-table :data="filteredList" v-loading="loading" style="width:100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column label="主机" width="120">
        <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
      </el-table-column>
      <el-table-column label="类型" width="100">
        <template #default="{ row }"><el-tag type="success">{{ row.software_type.toUpperCase() }}</el-tag></template>
      </el-table-column>
      <el-table-column prop="name" label="名称" min-width="180" />
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column prop="install_path" label="安装路径" min-width="150" />
      <el-table-column label="环境变量" width="90">
        <template #default="{ row }">
          <el-tag :type="row.env_configured ? 'success' : 'info'" size="small">{{ row.env_configured ? '已配置' : '未配置' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="服务状态" width="90">
        <template #default="{ row }">
          <el-tag v-if="row.service_status === 'running'" type="success" size="small" effect="dark">运行中</el-tag>
          <el-tag v-else-if="row.service_status === 'stopped'" type="danger" size="small">已停止</el-tag>
          <span v-else class="na">-</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <template v-if="row.service_status">
            <el-button v-if="row.service_status === 'stopped'" type="success" size="small" :loading="row._controlling" @click="controlService(row, 'start')">启动</el-button>
            <el-button v-if="row.service_status === 'running'" type="danger" size="small" :loading="row._controlling" @click="controlService(row, 'stop')">停止</el-button>
            <el-button v-if="row.service_status === 'running'" type="warning" size="small" :loading="row._controlling" @click="controlService(row, 'restart')">重启</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { softwareApi, hostApi, wsApi } from '../../api'
import { formatDate } from '../../composables/useFormatters'

const props = defineProps({
  softwareFilter: { type: String, default: '' }
})

const hosts = ref([])
const list = ref([])
const loading = ref(false)
const lastDetectTime = ref(localStorage.getItem('lastDetectTime') || '')

const updateDetectTime = () => {
  const now = new Date()
  const hh = String(now.getHours()).padStart(2, '0')
  const mm = String(now.getMinutes()).padStart(2, '0')
  const ss = String(now.getSeconds()).padStart(2, '0')
  lastDetectTime.value = `${hh}:${mm}:${ss}`
  localStorage.setItem('lastDetectTime', lastDetectTime.value)
}

const filteredList = computed(() => {
  if (!props.softwareFilter) return list.value
  return list.value.filter(s => s.software_type === props.softwareFilter)
})

const getHostName = (id) => {
  const h = hosts.value.find(h => h.id === id)
  return h ? h.name : `主机 ${id}`
}

const load = async () => {
  loading.value = true
  try {
    const data = await softwareApi.getAllInstalled()
    list.value = data.map(s => ({ ...s, _controlling: false }))
    if (list.value.length > 0) updateDetectTime()
  } finally { loading.value = false }
}
const loadHosts = async () => { hosts.value = await hostApi.list() }

const controlService = async (row, action) => {
  const actionCn = { start: '启动', stop: '停止', restart: '重启' }[action]
  row._controlling = true
  try {
    const r = await softwareApi.serviceControl(row.id, action)
    ElMessage.success(r.message || `${actionCn}命令已发送`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || `${actionCn}失败`)
  } finally {
    row._controlling = false
  }
}

const backfill = async () => {
  try {
    const r = await softwareApi.backfillInstalled()
    ElMessage.success(r.message || '补录完成')
    await load()
    updateDetectTime()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '补录失败') }
}

// 节流刷新: 心跳 10s 一次, 但列表最多 15s 刷新一次
let refreshTimer = null
let lastRefresh = 0
const debouncedLoad = () => {
  if (refreshTimer) return
  const elapsed = Date.now() - lastRefresh
  const delay = Math.max(0, 15000 - elapsed)
  refreshTimer = setTimeout(() => {
    refreshTimer = null
    lastRefresh = Date.now()
    load()
  }, delay)
}

let unsubscribe = null
onMounted(() => {
  loadHosts(); load()
  wsApi.connect()
  unsubscribe = wsApi.subscribe((msg) => {
    if (msg.type === 'installed_update') {
      // 已安装软件有变更，立即刷新
      updateDetectTime()
      load()
    } else if (msg.type === 'host_update') {
      updateDetectTime()
    } else if (msg.type === 'task_update' && msg.data?.status === 'success') {
      load()
    }
  })
})
onUnmounted(() => {
  unsubscribe?.()
  if (refreshTimer) { clearTimeout(refreshTimer); refreshTimer = null }
})

defineExpose({ load })
</script>

<style scoped>
.card-header { display:flex; justify-content:space-between; align-items:center; }
.na { color:#c0c4cc; font-size:12px; }
</style>
