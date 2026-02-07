<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>HBase 集群部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="form-label">HBase 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" filterable style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`HBase ${v.version}${v.is_latest ? ' (最新)' : ''}`"
              :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="5">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" />
        </el-col>
        <el-col :span="6">
          <div class="form-label">Zookeeper 连接串</div>
          <el-input v-model="form.zookeeper_connect" placeholder="host1:2181,host2:2181" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">外部 ZK</div>
          <el-switch v-model="form.use_external_zk" style="margin-top:6px" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <div class="mode-bar">
        <el-tag type="success" size="large" effect="dark">
          分布式集群 ({{ selectedCount }} 节点)
        </el-tag>
        <span class="mode-hint">
          指定 Master 和 RegionServer 角色，依赖 JDK + Hadoop + Zookeeper
        </span>
      </div>

      <el-table :data="hostRows" style="width:100%" border class="role-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.selected" @change="onSelectionChange(row)" />
          </template>
        </el-table-column>
        <el-table-column label="主机" min-width="200">
          <template #default="{ row }">
            <div><b>{{ row.name }}</b></div>
            <div class="host-ip">{{ row.hostname }}</div>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="240">
          <template #default="{ row }">
            <el-radio-group v-model="row.role" :disabled="!row.selected" size="small">
              <el-radio-button value="master">Master</el-radio-button>
              <el-radio-button value="regionserver">RegionServer</el-radio-button>
              <el-radio-button value="all">Master+RS</el-radio-button>
            </el-radio-group>
          </template>
        </el-table-column>
      </el-table>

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

const emit = defineEmits(['deploy', 'sync'])
const hostRows = ref([])

watch(() => props.onlineHosts, (hosts) => {
  hostRows.value = hosts.map((h, idx) => ({
    id: h.id, name: h.name, hostname: h.hostname,
    selected: false, role: idx === 0 ? 'master' : 'regionserver'
  }))
}, { immediate: true })

const onSelectionChange = (row) => {
  if (!row.selected) return
  const selected = hostRows.value.filter(r => r.selected)
  if (selected.length === 1) selected[0].role = 'all'
}

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)
const canDeploy = computed(() => {
  if (!props.form.version || selectedCount.value === 0) return false
  return hostRows.value.some(r => r.selected && (r.role === 'master' || r.role === 'all'))
})

const handleDeploy = () => {
  emit('deploy', {
    version: props.form.version,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
    zookeeper_connect: props.form.zookeeper_connect,
    use_external_zk: props.form.use_external_zk,
    nodes: hostRows.value.filter(r => r.selected).map(r => ({
      host_id: r.id, role: r.role
    }))
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #43a047; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.deploy-form { padding:10px 0 0; }
.form-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }
.mode-bar { display:flex; align-items:center; gap:12px; margin:14px 0; padding:10px 14px; background:#f5f7fa; border-radius:8px; border:1px solid #ebeef5; }
.mode-hint { color:#606266; font-size:13px; }
.role-table { border-radius:8px; overflow:hidden; }
.role-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.host-ip { color:#909399; font-size:12px; }
</style>
