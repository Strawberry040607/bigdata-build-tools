<template>
  <div class="page">
    <SparkDeployForm
      :form="form" :versions="versions" :onlineHosts="onlineHosts"
      :deploying="deploying" :syncing="syncing"
      @deploy="deploy" @sync="syncVersions"
    />
    <ServiceControlCard softwareFilter="spark" />
    <ConfigEditor softwareFilter="spark" />
    <TaskList ref="taskListRef" softwareFilter="spark" />
    <InstalledList softwareFilter="spark" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi, hostApi } from '../../api'
import SparkDeployForm from '../../components/software/SparkDeployForm.vue'
import ServiceControlCard from '../../components/software/ServiceControlCard.vue'
import ConfigEditor from '../../components/software/ConfigEditor.vue'
import TaskList from '../../components/software/TaskList.vue'
import InstalledList from '../../components/software/InstalledList.vue'

const hosts = ref([])
const versions = ref([])
const deploying = ref(false)
const syncing = ref(false)
const taskListRef = ref(null)

const form = ref({
  version: '', install_path: '/opt/module/spark', set_env: true,
  deploy_mode: 'standalone', worker_cores: 0, worker_memory: '',
  history_server: true
})

const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => { hosts.value = await hostApi.list() }
const loadVersions = async () => { try { versions.value = await softwareApi.getSparkVersions() } catch { /* */ } }

const syncVersions = async () => {
  syncing.value = true
  try {
    const r = await softwareApi.syncVersions()
    ElMessage.success(r.message || '同步完成')
    await loadVersions()
  } catch (e) { ElMessage.error('同步失败: ' + (e.response?.data?.detail || e.message)) }
  finally { syncing.value = false }
}

const deploy = async (deployData) => {
  deploying.value = true
  try {
    const result = await softwareApi.deploySpark(deployData)
    ElMessage.success(result.message)
    taskListRef.value?.loadTasks()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '部署失败') }
  finally { deploying.value = false }
}

onMounted(() => { loadHosts(); loadVersions() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
</style>
