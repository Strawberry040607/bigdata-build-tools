<template>
  <el-card>
    <template #header>
      <div class="card-header">
        <span>安装任务</span>
        <div style="display:flex;gap:8px;">
          <el-popconfirm title="清理所有已完成/失败/已取消的任务记录?" @confirm="clearTasks">
            <template #reference>
              <el-button size="small" type="danger" plain>清理已完成</el-button>
            </template>
          </el-popconfirm>
          <el-button size="small" @click="loadTasks"><el-icon><Refresh /></el-icon> 刷新</el-button>
        </div>
      </div>
    </template>
    <el-table :data="filteredTasks" v-loading="loading" style="width:100%">
      <el-table-column prop="id" label="ID" width="60" />
      <el-table-column label="主机" width="120">
        <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
      </el-table-column>
      <el-table-column label="任务类型" width="130">
        <template #default="{ row }"><el-tag>{{ formatTaskType(row.task_type) }}</el-tag></template>
      </el-table-column>
      <el-table-column label="参数" min-width="200" show-overflow-tooltip>
        <template #default="{ row }">
          <span v-if="row.params" class="params-text">{{ formatParams(row.params) }}</span>
          <span v-else class="na">-</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="getTaskStatusType(row.status)">{{ getTaskStatusText(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="进度" width="150">
        <template #default="{ row }">
          <el-progress :percentage="row.progress" :status="getProgressStatus(row.status)" :stroke-width="10" />
        </template>
      </el-table-column>
      <el-table-column label="创建时间" width="160">
        <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="240" fixed="right">
        <template #default="{ row }">
          <el-button :type="isActive(row.status) ? 'warning' : 'info'" size="small" @click="showDetail(row)">
            {{ isActive(row.status) ? '查看日志' : '详情' }}
          </el-button>
          <el-popconfirm v-if="isActive(row.status)" title="确定取消此任务?" @confirm="cancelTask(row.id)">
            <template #reference><el-button type="warning" size="small">取消</el-button></template>
          </el-popconfirm>
          <el-popconfirm v-if="isFinished(row.status)" title="确定删除此任务记录?" @confirm="deleteTask(row.id)">
            <template #reference><el-button type="danger" size="small">删除</el-button></template>
          </el-popconfirm>
        </template>
      </el-table-column>
    </el-table>

    <TaskDetailDialog v-model:visible="detailVisible" :task="currentTask" :hostName="getHostName(currentTask?.host_id)" />
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { softwareApi, hostApi, wsApi } from '../../api'
import { formatDate, getTaskStatusType, getTaskStatusText } from '../../composables/useFormatters'
import TaskDetailDialog from './TaskDetailDialog.vue'

const props = defineProps({
  softwareFilter: { type: String, default: '' } // "jdk", "hadoop", "" for all
})

const hosts = ref([])
const tasks = ref([])
const loading = ref(false)
const detailVisible = ref(false)
const currentTask = ref(null)

const filteredTasks = computed(() => {
  if (!props.softwareFilter) return tasks.value
  return tasks.value.filter(t => {
    // execute_script 模式: 按 params 中的 software_type 过滤
    if (t.task_type === 'execute_script' && t.params) {
      try {
        const p = JSON.parse(t.params)
        return p.software_type === props.softwareFilter
      } catch { return false }
    }
    // 兼容旧任务类型
    return t.task_type.includes(props.softwareFilter)
  })
})

const getHostName = (id) => {
  const h = hosts.value.find(h => h.id === id)
  return h ? h.name : `主机 ${id}`
}

const loadTasks = async () => { loading.value = true; try { tasks.value = await softwareApi.getSoftwareTasks() } finally { loading.value = false } }
const loadHosts = async () => { hosts.value = await hostApi.list() }

const showDetail = (task) => { currentTask.value = task; detailVisible.value = true }
const cancelTask = async (id) => {
  try { await softwareApi.cancelTask(id); ElMessage.success('取消指令已发送'); loadTasks() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '取消失败') }
}
const deleteTask = async (id) => {
  try { await softwareApi.deleteTask(id); ElMessage.success('已删除'); loadTasks() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '删除失败') }
}
const clearTasks = async () => {
  try { await softwareApi.clearFinishedTasks(); ElMessage.success('已清理'); loadTasks() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '清理失败') }
}

const isActive = (s) => ['pending', 'dispatched', 'running', 'cancelling'].includes(s)
const isFinished = (s) => ['success', 'failed', 'cancelled'].includes(s)
const formatTaskType = (t) => ({
  execute_script: '脚本执行',
  install_jdk: 'JDK 安装', uninstall_jdk: 'JDK 卸载',
  install_hadoop: 'Hadoop 部署', install_zookeeper: 'Zookeeper 部署'
})[t] || t
const formatParams = (s) => {
  try {
    const p = JSON.parse(s)
    const action = p.action === 'uninstall' ? '[卸载] ' : ''
    const st = p.software_type
    const labels = {
      jdk: () => `${p.vendor_name || 'JDK'} ${p.version} -> ${p.install_path}`,
      hadoop: () => `Hadoop ${p.version} [${(p.roles||[]).join(',')}] -> ${p.install_path}`,
      zookeeper: () => `ZK ${p.version} myid=${p.myid} -> ${p.install_path}`,
      spark: () => `Spark ${p.version} ${p.deploy_mode || ''} -> ${p.install_path}`,
      flink: () => `Flink ${p.version} ${p.deploy_mode || ''} -> ${p.install_path}`,
      flume: () => `Flume ${p.version} -> ${p.install_path}`,
      kafka: () => `Kafka ${p.version} broker=${p.broker_id ?? ''} -> ${p.install_path}`,
      hbase: () => `HBase ${p.version} ${p.role || ''} -> ${p.install_path}`,
      mysql: () => `MySQL ${p.version} port=${p.port || 3306}`,
      redis: () => `Redis ${p.version} port=${p.port || 6379} -> ${p.install_path}`,
      anaconda: () => `Anaconda ${p.version} -> ${p.install_path}`,
      env_init: () => `环境初始化 [${(p.items||[]).join(', ')}] → ${p.hostname_to_set || ''}`,
    }
    if (st && labels[st]) return action + labels[st]()
    // 兜底: 有 software_type 就显示名称+版本+路径
    if (st) return `${action}${st} ${p.version || ''} ${p.install_path ? '-> ' + p.install_path : ''}`.trim()
    // 兼容旧格式
    if (p.vendor_name) return `${p.vendor_name} JDK ${p.version} -> ${p.install_path}`
    if (p.roles) return `Hadoop ${p.version} [${p.roles.join(',')}] -> ${p.install_path}`
    if (p.myid !== undefined) return `ZK ${p.version} myid=${p.myid} -> ${p.install_path}`
    // 最终兜底: 截断显示, 不暴露脚本内容
    const brief = Object.keys(p).filter(k => k !== 'script').map(k => `${k}=${p[k]}`).join(', ')
    return brief.length > 80 ? brief.slice(0, 80) + '…' : brief
  } catch { return s.length > 80 ? s.slice(0, 80) + '…' : s }
}
const getProgressStatus = (s) => {
  if (s === 'success') return 'success'; if (s === 'failed') return 'exception'
  if (s === 'cancelled' || s === 'cancelling') return 'warning'; return undefined
}

// WebSocket for real-time updates
const handleWsMessage = (data) => {
  if (data.type === 'task_update') {
    const td = data.data
    const idx = tasks.value.findIndex(t => t.id === td.id)
    if (idx >= 0) tasks.value[idx] = { ...tasks.value[idx], ...td }
    if (currentTask.value?.id === td.id) currentTask.value = { ...currentTask.value, ...td }
  }
  if (data.type === 'task_log' && currentTask.value?.id === data.data?.task_id) {
    currentTask.value = { ...currentTask.value, output: (currentTask.value.output || '') + '\n' + data.data.line }
  }
}

let unsubscribe = null
onMounted(() => { loadHosts(); loadTasks(); wsApi.connect(); unsubscribe = wsApi.subscribe(handleWsMessage) })
onUnmounted(() => { if (unsubscribe) unsubscribe() })

// Expose reload for parent to call
defineExpose({ loadTasks })
</script>

<style scoped>
.card-header { display:flex; justify-content:space-between; align-items:center; }
.na { color:#c0c4cc; }
.params-text { display:block; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
:deep(.el-progress) { width:100%; }
</style>
