<template>
  <div class="hosts-page">
    <!-- Agent 安装命令 -->
    <InstallCommandCard v-model:serverIp="serverIp" :command="installCommand" />

    <!-- 主机列表 -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>主机列表</span>
          <el-button type="primary" @click="openDialog()">
            <el-icon><Plus /></el-icon>
            手动添加
          </el-button>
        </div>
      </template>

      <el-table :data="hosts" v-loading="loading" style="width: 100%">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="名称" width="100" />
        <el-table-column label="系统" width="180">
          <template #default="{ row }">
            <template v-if="parseOsInfo(row.os_info)">
              <div>{{ parseOsInfo(row.os_info).os }}</div>
              <div class="sub-text">
                {{ parseOsInfo(row.os_info).arch }}
                <el-tag v-if="parseOsInfo(row.os_info).pkg_manager" size="small" type="info" style="margin-left:4px">
                  {{ parseOsInfo(row.os_info).pkg_manager }}
                </el-tag>
              </div>
            </template>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="IP 地址" width="200">
          <template #default="{ row }">
            <div v-if="row.ip_addresses">
              <el-tag v-for="ip in parseIPs(row.ip_addresses)" :key="ip" size="small" style="margin: 2px;">{{ ip }}</el-tag>
            </div>
            <span v-else>{{ row.hostname }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="getHostStatusType(row.status)" effect="dark">{{ getHostStatusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="CPU" width="140">
          <template #default="{ row }">
            <div v-if="row.cpu_usage !== null" class="resource-cell">
              <el-progress :percentage="row.cpu_usage" :color="getProgressColor(row.cpu_usage)" :stroke-width="10" />
              <span class="resource-text">{{ row.cpu_cores }}核</span>
            </div>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="内存" width="160">
          <template #default="{ row }">
            <div v-if="row.memory_used !== null && row.memory_total" class="resource-cell">
              <el-progress :percentage="Math.round(row.memory_used / row.memory_total * 100)" :color="getProgressColor(Math.round(row.memory_used / row.memory_total * 100))" :stroke-width="10" />
              <span class="resource-text">{{ formatMB(row.memory_used) }}/{{ formatMB(row.memory_total) }}</span>
            </div>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="磁盘" width="140">
          <template #default="{ row }">
            <div v-if="row.disk_used !== null && row.disk_total" class="resource-cell">
              <el-progress :percentage="Math.round(row.disk_used / row.disk_total * 100)" :color="getProgressColor(Math.round(row.disk_used / row.disk_total * 100))" :stroke-width="10" />
              <span class="resource-text">{{ row.disk_used }}G/{{ row.disk_total }}G</span>
            </div>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="负载" width="100">
          <template #default="{ row }">
            <span v-if="row.load_avg">{{ row.load_avg }}</span>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="80">
          <template #default="{ row }">
            <el-tag :type="row.is_agent_managed ? 'success' : 'info'" size="small">{{ row.is_agent_managed ? 'Agent' : '手动' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最后心跳" width="100">
          <template #default="{ row }">
            <span v-if="row.last_heartbeat" class="heartbeat-time">{{ formatRelativeTime(row.last_heartbeat) }}</span>
            <span v-else class="na">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="280" fixed="right">
          <template #default="{ row }">
            <el-button v-if="!row.is_agent_managed" type="primary" size="small" @click="testHost(row)" :loading="row.testing">测试</el-button>
            <el-button v-if="row.status === 'online'" type="success" size="small" @click="$router.push(`/terminal?host_id=${row.id}`)">终端</el-button>
            <el-button type="info" size="small" @click="showDetail(row)">详情</el-button>
            <el-button type="danger" size="small" @click="confirmDeleteHost(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="editingHost ? '编辑主机' : '添加主机'" width="500px">
      <el-form :model="form" label-width="100px" :rules="rules" ref="formRef">
        <el-form-item label="名称" prop="name">
          <el-input v-model="form.name" placeholder="例如：node1" />
        </el-form-item>
        <el-form-item label="主机地址" prop="hostname">
          <el-input v-model="form.hostname" placeholder="IP 地址或域名" />
        </el-form-item>
        <el-form-item label="SSH 端口" prop="port">
          <el-input-number v-model="form.port" :min="1" :max="65535" />
        </el-form-item>
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" placeholder="SSH 用户名" />
        </el-form-item>
        <el-form-item label="认证方式">
          <el-radio-group v-model="authType">
            <el-radio value="password">密码</el-radio>
            <el-radio value="key">私钥</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="authType === 'password'" label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="SSH 密码" />
        </el-form-item>
        <el-form-item v-else label="私钥">
          <el-input v-model="form.private_key" type="textarea" :rows="4" placeholder="粘贴 SSH 私钥内容" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="info" @click="testConnection" :loading="testing">测试连接</el-button>
        <el-button type="primary" @click="saveHost" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- 主机详情 -->
    <HostDetailDialog v-model:visible="detailDialogVisible" :host="detailHost" />

    <!-- SSH 系统信息 -->
    <el-dialog v-model="infoDialogVisible" title="系统信息" width="400px">
      <el-descriptions :column="1" border v-if="systemInfo">
        <el-descriptions-item label="主机名">{{ systemInfo.hostname }}</el-descriptions-item>
        <el-descriptions-item label="操作系统">{{ systemInfo.os }}</el-descriptions-item>
        <el-descriptions-item label="内核版本">{{ systemInfo.kernel }}</el-descriptions-item>
        <el-descriptions-item label="内存">{{ systemInfo.memory }}</el-descriptions-item>
        <el-descriptions-item label="CPU 核数">{{ systemInfo.cpu_cores }}</el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { hostApi, agentApi, wsApi } from '../api'
import { formatMB, formatRelativeTime, getProgressColor, getHostStatusType, getHostStatusText, safeParseJSON } from '../composables/useFormatters'
import InstallCommandCard from '../components/hosts/InstallCommandCard.vue'
import HostDetailDialog from '../components/hosts/HostDetailDialog.vue'

const hosts = ref([])
const loading = ref(false)
const dialogVisible = ref(false)
const detailDialogVisible = ref(false)
const infoDialogVisible = ref(false)
const editingHost = ref(null)
const detailHost = ref(null)
const formRef = ref(null)
const saving = ref(false)
const testing = ref(false)
const authType = ref('password')
const systemInfo = ref(null)
const serverIp = ref('')

const form = ref({ name: '', hostname: '', port: 22, username: 'root', password: '', private_key: '' })
const rules = {
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  hostname: [{ required: true, message: '请输入主机地址', trigger: 'blur' }],
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }]
}

const installCommand = computed(() => agentApi.getInstallCommand(serverIp.value || null))
const parseIPs = (s) => safeParseJSON(s, [s])
const parseOsInfo = (s) => { if (!s) return null; try { return JSON.parse(s) } catch { return null } }

const loadHosts = async () => { loading.value = true; try { hosts.value = await hostApi.list() } finally { loading.value = false } }

const openDialog = (host = null) => {
  editingHost.value = host
  form.value = host ? { ...host } : { name: '', hostname: '', port: 22, username: 'root', password: '', private_key: '' }
  authType.value = host?.private_key ? 'key' : 'password'
  dialogVisible.value = true
}

const saveHost = async () => {
  await formRef.value.validate()
  saving.value = true
  try {
    const data = { ...form.value }
    if (authType.value === 'password') data.private_key = null; else data.password = null
    if (editingHost.value) { await hostApi.update(editingHost.value.id, data); ElMessage.success('主机已更新') }
    else { await hostApi.create(data); ElMessage.success('主机已添加') }
    dialogVisible.value = false; loadHosts()
  } finally { saving.value = false }
}

const confirmDeleteHost = async (host) => {
  const isAgent = host.is_agent_managed
  const isOnline = host.status === 'online'
  let msg = `<p>确定删除主机 <b>${host.name}</b> (${host.hostname})？</p>`
  msg += '<p style="color:#909399;font-size:13px;margin-top:8px">以下数据将被永久清除：</p>'
  msg += '<ul style="color:#909399;font-size:13px;margin:4px 0 0 16px;padding:0;list-style:disc inside">'
  msg += '<li>所有安装任务记录</li><li>已安装软件记录</li>'
  if (isAgent) {
    msg += isOnline
      ? '<li style="color:#67C23A">Agent 在线 — 将自动卸载远程 Agent 服务及文件</li>'
      : '<li style="color:#E6A23C">Agent 离线 — 远程 Agent 文件需登录主机手动清理</li>'
  }
  msg += '</ul>'
  try {
    await ElMessageBox.confirm(msg, '删除主机', {
      confirmButtonText: '确定删除',
      cancelButtonText: '取消',
      type: 'warning',
      dangerouslyUseHTMLString: true,
      confirmButtonClass: 'el-button--danger',
    })
    const result = await hostApi.delete(host.id)
    ElMessage.success(result.message || '主机已删除')
    if (result.agent_cleanup) ElMessage.info(result.agent_cleanup)
    loadHosts()
  } catch { /* 用户取消 */ }
}

const testConnection = async () => {
  testing.value = true
  try {
    const data = { ...form.value }
    if (authType.value === 'password') data.private_key = null; else data.password = null
    const result = await hostApi.testConnection(data)
    if (result.success) { ElMessage.success('连接成功'); systemInfo.value = result.system_info; infoDialogVisible.value = true }
    else ElMessage.error(result.message)
  } finally { testing.value = false }
}

const testHost = async (host) => {
  host.testing = true
  try {
    const result = await hostApi.test(host.id)
    if (result.success) { ElMessage.success('连接成功'); systemInfo.value = result.system_info; infoDialogVisible.value = true }
    else ElMessage.error(result.message)
    loadHosts()
  } finally { host.testing = false }
}

const showDetail = (host) => { detailHost.value = host; detailDialogVisible.value = true }

const handleWsMessage = (data) => {
  if (data.type === 'host_update' || data.type === 'host_registered') {
    const hostData = data.data
    const index = hosts.value.findIndex(h => h.id === hostData.id)
    if (index >= 0) hosts.value[index] = { ...hosts.value[index], ...hostData }
    else loadHosts()
  }
  if (data.type === 'host_deleted') {
    hosts.value = hosts.value.filter(h => h.id !== data.data.id)
  }
}

let unsubscribe = null
onMounted(() => { loadHosts(); wsApi.connect(); unsubscribe = wsApi.subscribe(handleWsMessage) })
onUnmounted(() => { if (unsubscribe) unsubscribe() })
</script>

<style scoped>
.hosts-page { display: flex; flex-direction: column; gap: 20px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.resource-cell { display: flex; flex-direction: column; gap: 4px; }
.resource-text { font-size: 12px; color: #909399; }
.na { color: #c0c4cc; }
.sub-text { color: #909399; font-size: 12px; }
.heartbeat-time { font-size: 12px; color: #909399; }
:deep(.el-progress) { width: 100%; }
:deep(.el-progress__text) { font-size: 12px !important; }
</style>
