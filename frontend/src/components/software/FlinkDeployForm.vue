<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Flink 集群部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="form-label">Flink 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" filterable style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`Flink ${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="6">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" />
        </el-col>
        <el-col :span="5">
          <div class="form-label">部署模式</div>
          <el-select v-model="form.deploy_mode" style="width:100%">
            <el-option label="Standalone (自管集群)" value="standalone" />
            <el-option label="YARN (依赖 Hadoop)" value="yarn" />
            <el-option label="Local (单机)" value="local" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <div class="form-label">TM Slots</div>
          <el-input-number v-model="form.taskmanager_slots" :min="0" style="width:100%" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <div class="mode-bar">
        <el-tag :type="modeTagType" size="large" effect="dark">{{ modeText }}</el-tag>
        <span class="mode-hint">{{ modeDesc }}</span>
      </div>

      <el-table :data="hostRows" style="width:100%" border class="role-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }"><el-checkbox v-model="row.selected" /></template>
        </el-table-column>
        <el-table-column label="主机" min-width="160">
          <template #default="{ row }">
            <div><b>{{ row.name }}</b></div>
            <div class="host-ip">{{ row.hostname }}</div>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="200" v-if="form.deploy_mode === 'standalone'">
          <template #default="{ row }">
            <el-radio-group v-model="row.role" :disabled="!row.selected" size="small">
              <el-radio-button value="jobmanager">JobManager</el-radio-button>
              <el-radio-button value="taskmanager">TaskManager</el-radio-button>
              <el-radio-button value="all">JM+TM</el-radio-button>
            </el-radio-group>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="120" v-else>
          <template #default="{ row }">
            <el-tag v-if="row.selected" type="success" size="small">
              {{ form.deploy_mode === 'yarn' ? 'Flink Client' : 'Local' }}
            </el-tag>
            <span v-else class="text-muted">未选中</span>
          </template>
        </el-table-column>
      </el-table>

      <div style="text-align:center;margin-top:16px">
        <el-button type="primary" size="large" @click="handleDeploy" :loading="deploying" :disabled="!canDeploy">
          <el-icon><Upload /></el-icon> 开始部署
        </el-button>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { Refresh, Upload } from '@element-plus/icons-vue'

const props = defineProps({
  form: { type: Object, required: true },
  versions: { type: Array, default: () => [] },
  onlineHosts: { type: Array, default: () => [] },
  deploying: { type: Boolean, default: false },
  syncing: { type: Boolean, default: false }
})
const emit = defineEmits(['deploy', 'sync'])

const hostRows = ref([])
watch(() => props.onlineHosts, (hosts) => {
  hostRows.value = hosts.map((h, idx) => ({
    id: h.id, name: h.name, hostname: h.hostname,
    selected: false, role: idx === 0 ? 'jobmanager' : 'taskmanager'
  }))
}, { immediate: true })

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)
const modeText = computed(() => ({ standalone: `Standalone (${selectedCount.value} 节点)`, yarn: `YARN (${selectedCount.value} 节点)`, local: `Local (${selectedCount.value} 节点)` })[props.form.deploy_mode] || '')
const modeTagType = computed(() => ({ standalone: 'warning', yarn: 'success', local: 'info' })[props.form.deploy_mode] || 'info')
const modeDesc = computed(() => ({ standalone: 'Flink 自管集群，指定 JobManager 和 TaskManager', yarn: '依赖 Hadoop YARN，需先部署 Hadoop', local: '单机模式，适合测试' })[props.form.deploy_mode] || '')

const canDeploy = computed(() => {
  if (!props.form.version || selectedCount.value === 0) return false
  if (props.form.deploy_mode === 'standalone') return hostRows.value.some(r => r.selected && (r.role === 'jobmanager' || r.role === 'all'))
  return true
})

const handleDeploy = () => {
  emit('deploy', {
    version: props.form.version, install_path: props.form.install_path,
    set_env: props.form.set_env, deploy_mode: props.form.deploy_mode,
    taskmanager_slots: props.form.taskmanager_slots || 0,
    taskmanager_memory: props.form.taskmanager_memory || '',
    jobmanager_memory: props.form.jobmanager_memory || '',
    nodes: hostRows.value.filter(r => r.selected).map(r => ({
      host_id: r.id, role: props.form.deploy_mode === 'standalone' ? r.role : 'all'
    }))
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #e91e63; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.deploy-form { padding:10px 0 0; }
.form-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }
.mode-bar { display:flex; align-items:center; gap:12px; margin:14px 0; padding:10px 14px; background:#f5f7fa; border-radius:8px; border:1px solid #ebeef5; }
.mode-hint { color:#606266; font-size:13px; }
.role-table { border-radius:8px; overflow:hidden; }
.role-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.host-ip { color:#909399; font-size:12px; }
.text-muted { color:#c0c4cc; font-size:12px; }
</style>
