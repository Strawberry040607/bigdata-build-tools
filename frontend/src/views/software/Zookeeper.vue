<template>
  <div class="page">
    <ZookeeperDeployForm
      :form="form" :versions="versions" :onlineHosts="onlineHosts"
      :deploying="deploying" :syncing="syncing"
      @deploy="deploy" @sync="syncVersions"
    />
    <ServiceControlCard softwareFilter="zookeeper" />
    <ConfigEditor softwareFilter="zookeeper" />
    <TaskList ref="taskListRef" softwareFilter="zookeeper" />
    <InstalledList softwareFilter="zookeeper" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi, hostApi } from '../../api'
import ZookeeperDeployForm from '../../components/software/ZookeeperDeployForm.vue'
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
  version: '', install_path: '/opt/module/zookeeper', set_env: true,
  client_port: 2181, tick_time: 2000, init_limit: 10, sync_limit: 5,
  data_dir: ''
})

const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => { hosts.value = await hostApi.list() }
const loadVersions = async () => { try { versions.value = await softwareApi.getZookeeperVersions() } catch { /* */ } }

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
    const result = await softwareApi.deployZookeeper(deployData || form.value)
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
