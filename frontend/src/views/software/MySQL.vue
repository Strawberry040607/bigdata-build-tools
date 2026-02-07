<template>
  <div class="page">
    <MySQLDeployForm
      :form="form" :onlineHosts="onlineHosts"
      :deploying="deploying" @deploy="deploy"
    />
    <ServiceControlCard softwareFilter="mysql" />
    <TaskList ref="taskListRef" softwareFilter="mysql" />
    <InstalledList softwareFilter="mysql" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi, hostApi } from '../../api'
import MySQLDeployForm from '../../components/software/MySQLDeployForm.vue'
import ServiceControlCard from '../../components/software/ServiceControlCard.vue'
import TaskList from '../../components/software/TaskList.vue'
import InstalledList from '../../components/software/InstalledList.vue'

const hosts = ref([])
const deploying = ref(false)
const taskListRef = ref(null)

const form = ref({
  version: '8.0', root_password: 'root', port: 3306,
  data_dir: '/var/lib/mysql', bind_address: '0.0.0.0',
  charset: 'utf8mb4', allow_remote: true
})

const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => { hosts.value = await hostApi.list() }

const deploy = async (deployData) => {
  deploying.value = true
  try {
    const result = await softwareApi.deployMySQL(deployData)
    ElMessage.success(result.message)
    taskListRef.value?.loadTasks()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '部署失败') }
  finally { deploying.value = false }
}

onMounted(() => { loadHosts() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
</style>
