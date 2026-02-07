<template>
  <div class="page">
    <RedisDeployForm
      :form="form" :onlineHosts="onlineHosts"
      :deploying="deploying" @deploy="deploy"
    />
    <ServiceControlCard softwareFilter="redis" />
    <TaskList ref="taskListRef" softwareFilter="redis" />
    <InstalledList softwareFilter="redis" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi, hostApi } from '../../api'
import RedisDeployForm from '../../components/software/RedisDeployForm.vue'
import ServiceControlCard from '../../components/software/ServiceControlCard.vue'
import TaskList from '../../components/software/TaskList.vue'
import InstalledList from '../../components/software/InstalledList.vue'

const hosts = ref([])
const deploying = ref(false)
const taskListRef = ref(null)

const form = ref({
  port: 6379, password: '', bind_address: '0.0.0.0',
  maxmemory: '', maxmemory_policy: 'noeviction',
  databases: 16, appendonly: true, protected_mode: false
})

const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => { hosts.value = await hostApi.list() }

const deploy = async (deployData) => {
  deploying.value = true
  try {
    const result = await softwareApi.deployRedis(deployData)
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
