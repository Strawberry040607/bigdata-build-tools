<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Flume Agent 部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: 版本 + 路径 + 环境变量 -->
      <el-row :gutter="16">
        <el-col :span="8">
          <div class="form-label">Flume 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" filterable style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`Flume ${v.version}${v.is_latest ? ' (最新)' : ''}`"
              :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="10">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" />
        </el-col>
        <el-col :span="6">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- 说明 -->
      <div class="mode-bar">
        <el-tag type="primary" size="large" effect="dark">
          Agent 模式 ({{ selectedCount }} 节点)
        </el-tag>
        <span class="mode-hint">
          每台主机独立部署一个 Flume Agent，安装后可自定义 Source → Channel → Sink 配置
        </span>
      </div>

      <!-- 主机选择 -->
      <el-table :data="hostRows" style="width:100%" border class="role-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="主机" min-width="200">
          <template #default="{ row }">
            <div><b>{{ row.name }}</b></div>
            <div class="host-ip">{{ row.hostname }}</div>
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="120">
          <template #default="{ row }">
            <el-tag v-if="row.selected" type="success" size="small">Flume Agent</el-tag>
            <span v-else class="text-muted">未选中</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 部署按钮 -->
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
  hostRows.value = hosts.map(h => ({
    id: h.id, name: h.name, hostname: h.hostname, selected: false
  }))
}, { immediate: true })

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)
const canDeploy = computed(() => props.form.version && selectedCount.value > 0)

const handleDeploy = () => {
  const host_ids = hostRows.value.filter(r => r.selected).map(r => r.id)
  emit('deploy', {
    version: props.form.version,
    host_ids,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #00bfa5; }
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
