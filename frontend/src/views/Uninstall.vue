<template>
  <div class="page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>卸载中心</span>
          <el-button size="small" @click="loadData"><el-icon><Refresh /></el-icon> 刷新</el-button>
        </div>
      </template>

      <div class="filter-row">
        <el-select v-model="filterType" placeholder="按类型筛选" clearable style="width:160px">
          <el-option label="全部" value="" />
          <el-option label="JDK" value="jdk" />
          <el-option label="Hadoop" value="hadoop" />
          <el-option label="Spark" value="spark" />
          <el-option label="Zookeeper" value="zookeeper" />
          <el-option label="MySQL" value="mysql" />
        </el-select>
        <el-select v-model="filterHost" placeholder="按主机筛选" clearable style="width:200px">
          <el-option v-for="h in hosts" :key="h.id" :label="`${h.name} (${h.hostname})`" :value="h.id" />
        </el-select>
      </div>

      <el-table :data="filteredList" v-loading="loading" style="width:100%" empty-text="暂无已安装的软件">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column label="主机" min-width="130">
          <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
        </el-table-column>
        <el-table-column label="类型" min-width="100">
          <template #default="{ row }">
            <el-tag :type="typeTag[row.software_type] || 'info'" size="small" effect="dark">
              {{ row.software_type.toUpperCase() }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" min-width="200" />
        <el-table-column prop="version" label="版本" min-width="100" />
        <el-table-column prop="install_path" label="安装路径" min-width="180" />
        <el-table-column label="服务状态" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.service_status === 'running'" type="success" size="small" effect="dark">运行中</el-tag>
            <el-tag v-else-if="row.service_status === 'stopped'" type="danger" size="small">已停止</el-tag>
            <span v-else style="color:#c0c4cc;font-size:12px;">-</span>
          </template>
        </el-table-column>
        <el-table-column label="安装时间" min-width="160">
          <template #default="{ row }">{{ formatDate(row.installed_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-popconfirm
              :title="`确定卸载 ${row.name}？此操作不可恢复！`"
              confirm-button-text="确定卸载"
              cancel-button-text="取消"
              confirm-button-type="danger"
              @confirm="handleUninstall(row)"
            >
              <template #reference>
                <el-button type="danger" size="small" :loading="row._uninstalling">卸载</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 卸载任务列表 -->
    <el-card style="margin-top:16px">
      <template #header>
        <div class="card-header"><span>卸载任务</span></div>
      </template>
      <el-table :data="uninstallTasks" style="width:100%" empty-text="暂无卸载任务">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column label="主机" min-width="120">
          <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
        </el-table-column>
        <el-table-column label="软件" min-width="160">
          <template #default="{ row }">{{ parseUninstallInfo(row.params) }}</template>
        </el-table-column>
        <el-table-column label="状态" min-width="100">
          <template #default="{ row }">
            <el-tag :type="statusType[row.status] || 'info'" size="small">{{ statusText[row.status] || row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="进度" min-width="160">
          <template #default="{ row }">
            <el-progress :percentage="row.progress || 0" :stroke-width="8"
              :status="row.status === 'success' ? 'success' : row.status === 'failed' ? 'exception' : undefined" />
          </template>
        </el-table-column>
        <el-table-column label="时间" min-width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button :type="['running','dispatched','pending'].includes(row.status) ? 'warning' : 'info'" size="small" @click="showLog(row)">
              {{ ['running','dispatched','pending'].includes(row.status) ? '日志' : '详情' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 日志弹窗 -->
    <TaskDetailDialog v-model:visible="logVisible" :task="logTask" :hostName="getHostName(logTask?.host_id)" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { softwareApi, hostApi, wsApi } from '../api'
import { formatDate } from '../composables/useFormatters'
import TaskDetailDialog from '../components/software/TaskDetailDialog.vue'

const hosts = ref([])
const installed = ref([])
const tasks = ref([])
const loading = ref(false)
const filterType = ref('')
const filterHost = ref('')
const logVisible = ref(false)
const logTask = ref(null)

const typeTag = { jdk: 'warning', hadoop: '', spark: 'danger', zookeeper: 'success', mysql: 'info' }
const statusType = { pending: 'info', dispatched: '', running: 'warning', success: 'success', failed: 'danger', cancelled: 'info' }
const statusText = { pending: '等待中', dispatched: '已下发', running: '运行中', success: '成功', failed: '失败', cancelled: '已取消' }

const filteredList = computed(() => {
  let list = installed.value
  if (filterType.value) list = list.filter(s => s.software_type === filterType.value)
  if (filterHost.value) list = list.filter(s => s.host_id === filterHost.value)
  return list
})

const uninstallTasks = computed(() =>
  tasks.value.filter(t => {
    try {
      const p = JSON.parse(t.params || '{}')
      return p.action === 'uninstall'
    } catch { return false }
  })
)

const getHostName = (id) => {
  const h = hosts.value.find(h => h.id === id)
  return h ? `${h.name} (${h.hostname})` : `主机 ${id}`
}

const parseUninstallInfo = (paramsStr) => {
  try {
    const p = JSON.parse(paramsStr)
    return `${(p.software_type || '').toUpperCase()} ${p.version || ''}`
  } catch { return '-' }
}

const loadData = async () => {
  loading.value = true
  try {
    const [hostList, installedList, taskList] = await Promise.all([
      hostApi.list().catch(() => []),
      softwareApi.getAllInstalled().catch(() => []),
      softwareApi.getSoftwareTasks().catch(() => []),
    ])
    hosts.value = hostList
    installed.value = installedList.map(s => ({ ...s, _uninstalling: false }))
    tasks.value = taskList
  } finally {
    loading.value = false
  }
}

const handleUninstall = async (row) => {
  row._uninstalling = true
  try {
    const result = await softwareApi.uninstallSoftware(row.id)
    ElMessage.success(result.message)
    await loadData()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '卸载失败')
  } finally {
    row._uninstalling = false
  }
}

const showLog = (task) => { logTask.value = task; logVisible.value = true }

// WebSocket 实时更新
const handleWs = (data) => {
  if (data.type === 'task_update') {
    const d = data.data
    const idx = tasks.value.findIndex(t => t.id === d.id)
    if (idx >= 0) tasks.value[idx] = { ...tasks.value[idx], ...d }
    // 更新日志弹窗
    if (logTask.value?.id === d.id) logTask.value = { ...logTask.value, ...d }
  }
  if (data.type === 'task_log' && logTask.value?.id === data.data?.task_id) {
    logTask.value = { ...logTask.value, output: (logTask.value.output || '') + '\n' + data.data.line }
  }
}

let unsub = null
onMounted(() => { loadData(); wsApi.connect(); unsub = wsApi.subscribe(handleWs) })
onUnmounted(() => { if (unsub) unsub() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:16px; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-weight:600; }
.filter-row { display:flex; gap:12px; margin-bottom:14px; }
</style>
