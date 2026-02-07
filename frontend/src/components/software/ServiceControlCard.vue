<template>
  <el-card v-if="services.length > 0" class="service-card">
    <template #header>
      <div class="card-header">
        <span>服务管理</span>
        <el-button size="small" @click="load"><el-icon><Refresh /></el-icon> 刷新</el-button>
      </div>
    </template>
    <el-table :data="services" style="width:100%">
      <el-table-column label="主机" min-width="120">
        <template #default="{ row }">{{ getHostName(row.host_id) }}</template>
      </el-table-column>
      <el-table-column prop="name" label="软件" min-width="180" />
      <el-table-column prop="version" label="版本" width="100" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.service_status === 'running'" type="success" size="small" effect="dark">运行中</el-tag>
          <el-tag v-else-if="row.service_status === 'stopped'" type="danger" size="small">已停止</el-tag>
          <el-tag v-else type="info" size="small">未知</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="240">
        <template #default="{ row }">
          <el-button v-if="row.service_status === 'stopped'" type="success" size="small" :loading="row._controlling" @click="control(row, 'start')">
            <el-icon><VideoPlay /></el-icon> 启动
          </el-button>
          <el-button v-if="row.service_status === 'running'" type="danger" size="small" :loading="row._controlling" @click="control(row, 'stop')">
            <el-icon><VideoPause /></el-icon> 停止
          </el-button>
          <el-button v-if="row.service_status === 'running'" type="warning" size="small" :loading="row._controlling" @click="control(row, 'restart')">
            <el-icon><RefreshRight /></el-icon> 重启
          </el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, VideoPlay, VideoPause, RefreshRight } from '@element-plus/icons-vue'
import { softwareApi, hostApi, wsApi } from '../../api'

const props = defineProps({
  softwareFilter: { type: String, required: true }
})

const hosts = ref([])
const list = ref([])

const services = computed(() => {
  return list.value
    .filter(s => s.software_type === props.softwareFilter && s.service_status)
    .map(s => ({ ...s, _controlling: false }))
})

const getHostName = (id) => {
  const h = hosts.value.find(h => h.id === id)
  return h ? h.name : `主机 ${id}`
}

const load = async () => {
  try { list.value = await softwareApi.getAllInstalled() } catch { /* */ }
}
const loadHosts = async () => {
  try { hosts.value = await hostApi.list() } catch { /* */ }
}

const control = async (row, action) => {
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

let unsubscribe = null
onMounted(() => {
  loadHosts(); load()
  wsApi.connect()
  unsubscribe = wsApi.subscribe((msg) => {
    if (msg.type === 'installed_update' || (msg.type === 'task_update' && msg.data?.status === 'success')) {
      load()
    }
  })
})
onUnmounted(() => { unsubscribe?.() })
</script>

<style scoped>
.card-header { display:flex; justify-content:space-between; align-items:center; }
.service-card { margin-bottom: 0; }
</style>
