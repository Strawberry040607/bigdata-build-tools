<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Hadoop 集群部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: Version + Path + Env -->
      <el-row :gutter="16">
        <el-col :span="8">
          <div class="form-label">Hadoop 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`Hadoop ${v.version}${v.is_latest ? ' (最新)' : ''}`"
              :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="8">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" placeholder="/opt/module/hadoop" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">副本数</div>
          <el-input-number v-model="form.replication" :min="1" :max="10" style="width:100%" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- Mode indicator -->
      <div class="mode-bar">
        <el-tag :type="deployMode === 'pseudo' ? 'warning' : 'success'" size="large" effect="dark">
          {{ deployMode === 'pseudo' ? '伪分布式模式' : selectedCount >= 2 ? '完全分布式模式' : '请选择主机' }}
        </el-tag>
        <span class="mode-hint" v-if="selectedCount > 0">
          已选 {{ selectedCount }} 台主机, {{ datanodeCount }} 个 DataNode, 建议副本数 {{ suggestedReplication }}
        </span>
      </div>

      <!-- Role Assignment Matrix -->
      <el-table :data="hostRows" style="width:100%" border class="role-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.selected" @change="onSelectionChange(row)" />
          </template>
        </el-table-column>
        <el-table-column label="主机" min-width="120">
          <template #default="{ row }">
            <div>
              <b>{{ row.name }}</b>
              <div class="host-ip">{{ row.hostname }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="NameNode" width="100" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.namenode" :disabled="!row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="2NN" width="80" align="center">
          <template #header>
            <el-tooltip content="SecondaryNameNode" placement="top">
              <span>2NN</span>
            </el-tooltip>
          </template>
          <template #default="{ row }">
            <el-checkbox v-model="row.secondarynamenode" :disabled="!row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="DataNode" width="100" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.datanode" :disabled="!row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="RM" width="80" align="center">
          <template #header>
            <el-tooltip content="ResourceManager" placement="top">
              <span>RM</span>
            </el-tooltip>
          </template>
          <template #default="{ row }">
            <el-checkbox v-model="row.resourcemanager" :disabled="!row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="NM" width="80" align="center">
          <template #header>
            <el-tooltip content="NodeManager" placement="top">
              <span>NM</span>
            </el-tooltip>
          </template>
          <template #default="{ row }">
            <el-checkbox v-model="row.nodemanager" :disabled="!row.selected" />
          </template>
        </el-table-column>
      </el-table>

      <!-- Deploy button -->
      <div style="text-align:center;margin-top:16px">
        <el-button type="primary" size="large" @click="handleDeploy" :loading="deploying" :disabled="!canDeploy">
          <el-icon><Upload /></el-icon>
          开始部署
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

const emit = defineEmits(['deploy', 'sync', 'update:form'])

// Build row data from online hosts
const hostRows = ref([])

watch(() => props.onlineHosts, (hosts) => {
  hostRows.value = hosts.map(h => ({
    id: h.id, name: h.name, hostname: h.hostname,
    selected: false,
    namenode: false, secondarynamenode: false, datanode: false,
    resourcemanager: false, nodemanager: false
  }))
}, { immediate: true })

// Auto-assign roles when selection changes
const onSelectionChange = (changedRow) => {
  if (!changedRow.selected) {
    // Deselected: clear all roles
    changedRow.namenode = false
    changedRow.secondarynamenode = false
    changedRow.datanode = false
    changedRow.resourcemanager = false
    changedRow.nodemanager = false
  }
  autoAssignRoles()
}

const autoAssignRoles = () => {
  const selected = hostRows.value.filter(r => r.selected)
  if (selected.length === 0) return

  if (selected.length === 1) {
    // Pseudo-distributed: all roles on one host
    const h = selected[0]
    h.namenode = true
    h.secondarynamenode = false // not needed in pseudo mode
    h.datanode = true
    h.resourcemanager = true
    h.nodemanager = true
    props.form.replication = 1
  } else {
    // Fully distributed
    // First host: NameNode + ResourceManager
    selected[0].namenode = true
    selected[0].resourcemanager = true
    selected[0].secondarynamenode = false
    selected[0].datanode = false
    selected[0].nodemanager = false

    // Second host: SecondaryNameNode + DataNode + NodeManager
    if (selected.length >= 2) {
      selected[1].secondarynamenode = true
      selected[1].namenode = false
      selected[1].resourcemanager = false
      selected[1].datanode = true
      selected[1].nodemanager = true
    }

    // Remaining hosts: DataNode + NodeManager
    for (let i = 2; i < selected.length; i++) {
      selected[i].namenode = false
      selected[i].secondarynamenode = false
      selected[i].resourcemanager = false
      selected[i].datanode = true
      selected[i].nodemanager = true
    }

    // Auto replication
    const dnCount = selected.filter(r => r.datanode).length
    props.form.replication = Math.min(3, dnCount)
  }
}

// Computed stats
const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)
const datanodeCount = computed(() => hostRows.value.filter(r => r.selected && r.datanode).length)
const suggestedReplication = computed(() => Math.min(3, datanodeCount.value || 1))

const deployMode = computed(() => {
  if (selectedCount.value === 0) return 'none'
  if (selectedCount.value === 1) return 'pseudo'
  return 'distributed'
})

const canDeploy = computed(() =>
  props.form.version &&
  props.form.install_path &&
  selectedCount.value > 0 &&
  hostRows.value.some(r => r.selected && r.namenode) &&
  hostRows.value.some(r => r.selected && r.datanode)
)

// Build host_roles and emit deploy
const handleDeploy = () => {
  const hostRoles = hostRows.value
    .filter(r => r.selected)
    .map(r => {
      const roles = []
      if (r.namenode) roles.push('namenode')
      if (r.secondarynamenode) roles.push('secondarynamenode')
      if (r.datanode) roles.push('datanode')
      if (r.resourcemanager) roles.push('resourcemanager')
      if (r.nodemanager) roles.push('nodemanager')
      return { host_id: r.id, roles }
    })
    .filter(hr => hr.roles.length > 0)

  // Emit deploy with the complete request payload
  emit('deploy', {
    version: props.form.version,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
    replication: props.form.replication,
    namenode_port: props.form.namenode_port || 9870,
    config_overrides: props.form.config_overrides || {},
    host_roles: hostRoles
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #409eff; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.deploy-form { padding:10px 0 0; }
.form-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }

.mode-bar {
  display:flex; align-items:center; gap:12px;
  margin:14px 0; padding:10px 14px;
  background:#f5f7fa; border-radius:8px; border:1px solid #ebeef5;
}
.mode-hint { color:#606266; font-size:13px; }

.role-table { border-radius:8px; overflow:hidden; }
.role-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.host-ip { color:#909399; font-size:12px; }
</style>
