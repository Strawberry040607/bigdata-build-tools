<template>
  <div class="page">
    <el-card class="deploy-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <span>集群环境初始化</span>
          <el-tag type="warning" effect="plain">安装任何组件前请先完成此步骤</el-tag>
        </div>
      </template>

      <div class="init-form">
        <!-- 配置项选择 -->
        <div class="section-title">配置项</div>
        <el-row :gutter="16">
          <el-col :span="5">
            <el-checkbox v-model="form.configure_hostname">设置主机名</el-checkbox>
          </el-col>
          <el-col :span="5">
            <el-checkbox v-model="form.configure_hosts_file">配置 /etc/hosts</el-checkbox>
          </el-col>
          <el-col :span="5">
            <el-checkbox v-model="form.configure_ssh_keys">SSH 免密登录</el-checkbox>
          </el-col>
          <el-col :span="5">
            <el-checkbox v-model="form.disable_firewall">关闭防火墙</el-checkbox>
          </el-col>
          <el-col :span="4">
            <el-checkbox v-model="form.disable_selinux">关闭 SELinux</el-checkbox>
          </el-col>
        </el-row>

        <!-- 说明 -->
        <div class="info-bar">
          <el-icon><InfoFilled /></el-icon>
          <span>
            勾选需要的配置项，选中主机并填写对应主机名。所有选中主机的 IP-主机名映射将写入每台机器的 /etc/hosts；
            SSH 免密会生成一对共享密钥分发到所有节点。
          </span>
        </div>

        <!-- 主机选择 + 主机名 -->
        <el-table :data="hostRows" style="width:100%" border class="host-table">
          <el-table-column label="选中" width="60" align="center">
            <template #default="{ row }">
              <el-checkbox v-model="row.selected" />
            </template>
          </el-table-column>
          <el-table-column label="主机名称" min-width="140">
            <template #default="{ row }">
              <b>{{ row.name }}</b>
            </template>
          </el-table-column>
          <el-table-column label="IP 地址" min-width="150">
            <template #default="{ row }">
              <code>{{ row.ip }}</code>
            </template>
          </el-table-column>
          <el-table-column label="目标主机名 (hostname)" min-width="200">
            <template #default="{ row }">
              <el-input v-model="row.hostname_to_set" :disabled="!row.selected"
                placeholder="如 hadoop101" size="small" />
            </template>
          </el-table-column>
          <el-table-column label="预览 (/etc/hosts)" min-width="200">
            <template #default="{ row }">
              <code v-if="row.selected" class="preview">{{ row.ip }}  {{ row.hostname_to_set }}</code>
              <span v-else class="text-muted">未选中</span>
            </template>
          </el-table-column>
        </el-table>

        <!-- 部署按钮 -->
        <div style="text-align:center;margin-top:20px">
          <el-button type="primary" size="large" @click="handleDeploy" :loading="deploying" :disabled="!canDeploy">
            <el-icon><SetUp /></el-icon>
            开始初始化
          </el-button>
        </div>
      </div>
    </el-card>

    <TaskList ref="taskListRef" softwareFilter="env_init" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { InfoFilled, SetUp } from '@element-plus/icons-vue'
import { softwareApi, hostApi } from '../api'
import TaskList from '../components/software/TaskList.vue'

const hosts = ref([])
const deploying = ref(false)
const taskListRef = ref(null)

const form = ref({
  configure_hostname: true,
  configure_hosts_file: true,
  configure_ssh_keys: true,
  disable_firewall: true,
  disable_selinux: true,
})

const hostRows = ref([])

const loadHosts = async () => {
  hosts.value = await hostApi.list()
  hostRows.value = hosts.value
    .filter(h => h.is_agent_managed && h.status === 'online')
    .map(h => ({
      id: h.id,
      name: h.name,
      ip: h.hostname,
      selected: true,
      // 默认主机名: 用 name 字段，去掉空格和特殊字符
      hostname_to_set: h.name.replace(/\s+/g, '-').toLowerCase()
    }))
}

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)
const anyChecked = computed(() =>
  form.value.configure_hostname || form.value.configure_hosts_file ||
  form.value.configure_ssh_keys || form.value.disable_firewall || form.value.disable_selinux
)
const canDeploy = computed(() => selectedCount.value > 0 && anyChecked.value)

const handleDeploy = async () => {
  const selectedHosts = hostRows.value.filter(r => r.selected)
  // 校验主机名
  const emptyHostname = selectedHosts.find(h => !h.hostname_to_set.trim())
  if (emptyHostname) {
    ElMessage.warning(`请为 ${emptyHostname.name} 填写目标主机名`)
    return
  }

  deploying.value = true
  try {
    const result = await softwareApi.envInit({
      hosts: selectedHosts.map(h => ({
        host_id: h.id,
        hostname_to_set: h.hostname_to_set.trim()
      })),
      ...form.value
    })
    ElMessage.success(result.message)
    taskListRef.value?.loadTasks()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '初始化失败')
  } finally {
    deploying.value = false
  }
}

onMounted(() => { loadHosts() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
.deploy-card { border-top: 3px solid #6366f1; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.init-form { padding:10px 0 0; }
.section-title { font-size:14px; font-weight:600; color:#303133; margin-bottom:12px; }
.info-bar { display:flex; align-items:flex-start; gap:8px; margin:16px 0; padding:12px 14px; background:#f0f1ff; border-radius:8px; border:1px solid #ddd; color:#606266; font-size:13px; line-height:1.6; }
.info-bar .el-icon { color:#6366f1; font-size:16px; margin-top:2px; flex-shrink:0; }
.host-table { border-radius:8px; overflow:hidden; margin-top:4px; }
.host-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.preview { color:#409eff; font-size:13px; }
.text-muted { color:#c0c4cc; font-size:12px; }
code { font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; font-size:13px; }
</style>
