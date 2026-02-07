<template>
  <div class="page">
    <JDKInstallForm
      :form="form" :jdkVersions="versions" :onlineHosts="onlineHosts"
      :hostsLoading="hostsLoading" :installing="installing" @install="install"
    />
    <TaskList ref="taskListRef" softwareFilter="jdk" />
    <InstalledList softwareFilter="jdk" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi, hostApi } from '../../api'
import JDKInstallForm from '../../components/software/JDKInstallForm.vue'
import TaskList from '../../components/software/TaskList.vue'
import InstalledList from '../../components/software/InstalledList.vue'

const hosts = ref([])
const hostsLoading = ref(false)
const versions = ref([])
const installing = ref(false)
const taskListRef = ref(null)

const form = ref({ vendor: '', version: '', install_path: '/opt/module/jdk', set_env: true, host_ids: [] })
const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => { hostsLoading.value = true; try { hosts.value = await hostApi.list() } finally { hostsLoading.value = false } }
const loadVersions = async () => { versions.value = await softwareApi.getJDKVersions() }

const install = async () => {
  installing.value = true
  try {
    const result = await softwareApi.installJDK(form.value)
    ElMessage.success(result.message)
    form.value.host_ids = []
    taskListRef.value?.loadTasks()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '安装失败') }
  finally { installing.value = false }
}

onMounted(() => { loadHosts(); loadVersions() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
</style>
