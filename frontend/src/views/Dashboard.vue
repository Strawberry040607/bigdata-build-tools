<template>
  <div class="dashboard">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :span="6" v-for="item in statCards" :key="item.label">
        <div class="stat-card" @click="$router.push(item.route)">
          <div class="stat-icon-box" :style="{ background: item.bg }">
            <el-icon :size="22" color="#fff"><component :is="item.icon" /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-label">{{ item.label }}</div>
            <div class="stat-value">{{ item.value }}</div>
            <div class="stat-sub" v-if="item.sub">{{ item.sub }}</div>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="middle-row" style="margin-top:16px">
      <!-- 主机状态概览 -->
      <el-col :span="14" style="display:flex;flex-direction:column">
        <el-card style="flex:1;display:flex;flex-direction:column">
          <template #header>
            <div class="card-header">
              <span>主机状态</span>
              <el-button type="primary" link size="small" @click="$router.push('/hosts')">查看全部</el-button>
            </div>
          </template>
          <el-table :data="hosts" style="width:100%" v-loading="loading" empty-text="暂无主机，请先添加">
            <el-table-column label="主机" min-width="160">
              <template #default="{ row }">
                <div><b>{{ row.name }}</b></div>
                <div class="sub-text">{{ row.hostname }}</div>
              </template>
            </el-table-column>
            <el-table-column label="系统" min-width="120">
              <template #default="{ row }">
                <template v-if="parseOsInfo(row.os_info)">
                  <div>{{ parseOsInfo(row.os_info).os }}</div>
                  <div class="sub-text">{{ parseOsInfo(row.os_info).pkg_manager || '' }}</div>
                </template>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" min-width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status === 'online' ? 'success' : row.status === 'offline' ? 'danger' : 'info'" size="small" effect="dark">
                  {{ statusText[row.status] || row.status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="CPU" min-width="120" align="center">
              <template #default="{ row }">
                <template v-if="row.cpu_usage != null">
                  <el-progress :percentage="row.cpu_usage" :stroke-width="6" :color="getUsageColor(row.cpu_usage)" :show-text="false" style="width:60px;display:inline-block" />
                  <span class="usage-text">{{ row.cpu_usage }}%</span>
                </template>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
            <el-table-column label="内存" min-width="120" align="center">
              <template #default="{ row }">
                <template v-if="row.memory_used != null && row.memory_total">
                  <el-progress :percentage="Math.round(row.memory_used / row.memory_total * 100)" :stroke-width="6" :color="getUsageColor(Math.round(row.memory_used / row.memory_total * 100))" :show-text="false" style="width:60px;display:inline-block" />
                  <span class="usage-text">{{ Math.round(row.memory_used / row.memory_total * 100) }}%</span>
                </template>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
            <el-table-column label="磁盘" min-width="120" align="center">
              <template #default="{ row }">
                <template v-if="row.disk_used != null && row.disk_total">
                  <el-progress :percentage="Math.round(row.disk_used / row.disk_total * 100)" :stroke-width="6" :color="getUsageColor(Math.round(row.disk_used / row.disk_total * 100))" :show-text="false" style="width:60px;display:inline-block" />
                  <span class="usage-text">{{ row.disk_used }}/{{ row.disk_total }}G</span>
                </template>
                <span v-else class="sub-text">-</span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- 右侧：快速操作 + 已安装软件 -->
      <el-col :span="10" style="display:flex;flex-direction:column">
        <!-- 快速操作 -->
        <el-card class="quick-card">
          <template #header>
            <div class="card-header"><span>快速操作</span></div>
          </template>
          <div class="quick-grid">
            <div class="quick-item" @click="$router.push('/hosts')">
              <el-icon size="22" color="#409eff"><Monitor /></el-icon>
              <span>主机管理</span>
            </div>
            <div class="quick-item" @click="$router.push('/software/jdk')">
              <el-icon size="22" color="#e6a23c"><Coffee /></el-icon>
              <span>安装 JDK</span>
            </div>
            <div class="quick-item" @click="$router.push('/software/hadoop')">
              <el-icon size="22" color="#409eff"><DataAnalysis /></el-icon>
              <span>部署 Hadoop</span>
            </div>
            <div class="quick-item" @click="$router.push('/software/zookeeper')">
              <el-icon size="22" color="#67c23a"><Connection /></el-icon>
              <span>部署 ZK</span>
            </div>
            <div class="quick-item" @click="$router.push('/software/mysql')">
              <el-icon size="22" color="#00bcd4"><Coin /></el-icon>
              <span>部署 MySQL</span>
            </div>
            <div class="quick-item" @click="$router.push('/tasks')">
              <el-icon size="22" color="#f56c6c"><List /></el-icon>
              <span>任务中心</span>
            </div>
          </div>
        </el-card>

        <!-- 已安装软件统计 -->
        <el-card style="margin-top:16px;flex:1">
          <template #header>
            <div class="card-header"><span>软件安装概况</span></div>
          </template>
          <div v-if="softwareStats.length > 0" class="software-list">
            <div v-for="sw in softwareStats" :key="sw.type" class="sw-row">
              <div class="sw-info">
                <el-tag :type="swTagType[sw.type] || 'info'" size="small" effect="dark">{{ sw.type.toUpperCase() }}</el-tag>
                <span class="sw-count">{{ sw.count }} 个实例</span>
              </div>
              <span class="sw-hosts">{{ sw.hostCount }} 台主机</span>
            </div>
          </div>
          <el-empty v-else description="尚未安装任何软件" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>

    <!-- 最近任务 -->
    <el-card style="margin-top:16px">
      <template #header>
        <div class="card-header">
          <span>最近任务</span>
          <el-button type="primary" link size="small" @click="$router.push('/tasks')">查看全部</el-button>
        </div>
      </template>
      <el-table :data="recentTasks" style="width:100%" v-loading="tasksLoading" empty-text="暂无任务">
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column label="主机" min-width="140">
          <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
        </el-table-column>
        <el-table-column label="类型" min-width="130">
          <template #default="{ row }"><el-tag size="small">{{ taskTypeText[row.task_type] || row.task_type }}</el-tag></template>
        </el-table-column>
        <el-table-column label="状态" min-width="100">
          <template #default="{ row }">
            <el-tag :type="taskStatusType[row.status] || 'info'" size="small">{{ taskStatusText[row.status] || row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="进度" min-width="160">
          <template #default="{ row }">
            <el-progress :percentage="row.progress || 0" :stroke-width="8"
              :status="row.status === 'success' ? 'success' : row.status === 'failed' ? 'exception' : undefined" />
          </template>
        </el-table-column>
        <el-table-column label="时间" min-width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { hostApi, softwareApi, wsApi } from '../api'

// ==================== 数据 ====================
const hosts = ref([])
const recentTasks = ref([])
const installedList = ref([])
const loading = ref(false)
const tasksLoading = ref(false)

const stats = ref({
  totalHosts: 0, onlineHosts: 0,
  installedSoftware: 0, runningTasks: 0, totalTasks: 0
})

const softwareStats = ref([])

// ==================== 统计卡片 ====================
import { computed } from 'vue'
import { Monitor as MonitorIcon, CircleCheck, Box as BoxIcon, Loading as LoadingIcon } from '@element-plus/icons-vue'

const statCards = computed(() => [
  {
    label: '主机总数', value: stats.value.totalHosts, icon: MonitorIcon,
    bg: '#409eff', route: '/hosts', sub: null
  },
  {
    label: '在线主机', value: stats.value.onlineHosts, icon: CircleCheck,
    bg: '#67c23a', route: '/hosts',
    sub: stats.value.totalHosts > 0 ? `${Math.round(stats.value.onlineHosts / stats.value.totalHosts * 100)}% 在线` : null
  },
  {
    label: '已安装软件', value: stats.value.installedSoftware, icon: BoxIcon,
    bg: '#e6a23c', route: '/software/jdk', sub: null
  },
  {
    label: '进行中任务', value: stats.value.runningTasks, icon: LoadingIcon,
    bg: stats.value.runningTasks > 0 ? '#f56c6c' : '#909399', route: '/tasks',
    sub: stats.value.totalTasks > 0 ? `共 ${stats.value.totalTasks} 个任务` : null
  }
])

// ==================== 常量映射 ====================
const statusText = { online: '在线', offline: '离线', unknown: '未知', error: '异常' }
const taskTypeText = { execute_script: '脚本执行', install_jdk: 'JDK 安装', uninstall_jdk: 'JDK 卸载', install_hadoop: 'Hadoop 部署', install_zookeeper: 'ZK 部署', install_mysql: 'MySQL 部署' }
const taskStatusType = { pending: 'info', dispatched: '', running: 'warning', success: 'success', failed: 'danger', cancelling: 'warning', cancelled: 'info' }
const taskStatusText = { pending: '等待中', dispatched: '已下发', running: '运行中', success: '成功', failed: '失败', cancelling: '取消中', cancelled: '已取消' }
const swTagType = { jdk: 'warning', hadoop: '', spark: 'danger', flink: 'danger', zookeeper: 'success', mysql: 'info' }

// ==================== 数据加载 ====================
const loadData = async () => {
  loading.value = true
  tasksLoading.value = true
  try {
    const [hostList, installed, tasks] = await Promise.all([
      hostApi.list().catch(() => []),
      softwareApi.getAllInstalled().catch(() => []),
      softwareApi.getSoftwareTasks().catch(() => [])
    ])

    hosts.value = hostList
    installedList.value = installed
    recentTasks.value = tasks.slice(0, 8)

    // 计算统计
    stats.value = {
      totalHosts: hostList.length,
      onlineHosts: hostList.filter(h => h.status === 'online').length,
      installedSoftware: installed.length,
      runningTasks: tasks.filter(t => ['pending', 'dispatched', 'running'].includes(t.status)).length,
      totalTasks: tasks.length
    }

    // 按软件类型聚合
    const swMap = {}
    for (const sw of installed) {
      if (!swMap[sw.software_type]) swMap[sw.software_type] = { type: sw.software_type, count: 0, hosts: new Set() }
      swMap[sw.software_type].count++
      swMap[sw.software_type].hosts.add(sw.host_id)
    }
    softwareStats.value = Object.values(swMap).map(s => ({ type: s.type, count: s.count, hostCount: s.hosts.size }))
  } catch (e) {
    console.error('Dashboard load error:', e)
  } finally {
    loading.value = false
    tasksLoading.value = false
  }
}

const getHostName = (id) => {
  const h = hosts.value.find(h => h.id === id)
  return h ? h.name : `主机 ${id}`
}

const parseOsInfo = (osInfoStr) => {
  if (!osInfoStr) return null
  try { return JSON.parse(osInfoStr) } catch { return null }
}

const formatTime = (t) => t ? new Date(t).toLocaleString('zh-CN') : '-'

const getUsageColor = (pct) => {
  if (pct >= 90) return '#f56c6c'
  if (pct >= 70) return '#e6a23c'
  return '#67c23a'
}

// ==================== WebSocket 实时更新 ====================
const handleWs = (data) => {
  if (data.type === 'host_update') {
    const d = data.data
    const idx = hosts.value.findIndex(h => h.id === d.id)
    if (idx >= 0) hosts.value[idx] = { ...hosts.value[idx], ...d }
    // 更新在线统计
    stats.value.onlineHosts = hosts.value.filter(h => h.status === 'online').length
  }
  if (data.type === 'task_update') {
    const d = data.data
    const idx = recentTasks.value.findIndex(t => t.id === d.id)
    if (idx >= 0) recentTasks.value[idx] = { ...recentTasks.value[idx], ...d }
    stats.value.runningTasks = recentTasks.value.filter(t => ['pending', 'dispatched', 'running'].includes(t.status)).length
  }
  if (data.type === 'installed_update') {
    // 已安装软件变更，重新拉取统计
    softwareApi.getAllInstalled().then(installed => {
      installedList.value = installed
      stats.value.installedSoftware = installed.length
      const swMap = {}
      for (const sw of installed) {
        if (!swMap[sw.software_type]) swMap[sw.software_type] = { type: sw.software_type, count: 0, hosts: new Set() }
        swMap[sw.software_type].count++
        swMap[sw.software_type].hosts.add(sw.host_id)
      }
      softwareStats.value = Object.values(swMap).map(s => ({ type: s.type, count: s.count, hostCount: s.hosts.size }))
    }).catch(() => {})
  }
}

let unsubscribe = null
onMounted(() => {
  loadData()
  wsApi.connect()
  unsubscribe = wsApi.subscribe(handleWs)
})
onUnmounted(() => { if (unsubscribe) unsubscribe() })
</script>

<style scoped>
.dashboard { display:flex; flex-direction:column; min-height: calc(100vh - 120px); }
.middle-row { flex:1; }
.stat-row { margin-bottom: 0; }

.stat-card {
  display: flex; align-items: center; gap: 16px;
  padding: 20px; background: #fff; border-radius: 8px;
  border: 1px solid #ebeef5; cursor: pointer;
  transition: box-shadow 0.2s;
}
.stat-card:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.08); }

.stat-icon-box {
  width: 48px; height: 48px; border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}

.stat-info { min-width: 0; }
.stat-label { font-size: 13px; color: #909399; line-height: 1; }
.stat-value { font-size: 26px; font-weight: 700; color: #303133; margin-top: 4px; line-height: 1.2; }
.stat-sub { font-size: 12px; color: #909399; margin-top: 4px; }

.card-header { display:flex; justify-content:space-between; align-items:center; font-weight:600; }

.sub-text { color:#909399; font-size:12px; }
.usage-text { font-size:11px; color:#606266; margin-left:4px; }

/* 快速操作网格 */
.quick-grid { display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; }
.quick-item {
  display:flex; flex-direction:column; align-items:center; gap:6px;
  padding:14px 8px; border-radius:8px; cursor:pointer;
  background:#f5f7fa; transition: background 0.2s;
  font-size:13px; color:#303133;
}
.quick-item:hover { background:#ecf5ff; }

/* 软件安装概况 */
.software-list { display:flex; flex-direction:column; gap:10px; }
.sw-row { display:flex; justify-content:space-between; align-items:center; }
.sw-info { display:flex; align-items:center; gap:8px; }
.sw-count { font-size:13px; color:#606266; }
.sw-hosts { font-size:12px; color:#909399; }
</style>
