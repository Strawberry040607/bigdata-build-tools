<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Anaconda 安装</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: Version + Path + Switches -->
      <el-row :gutter="16">
        <el-col :span="8">
          <div class="form-label">Anaconda 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`Anaconda3 ${v.version}${v.is_latest ? ' (最新)' : ''}`"
              :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="8">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" placeholder="/opt/module/anaconda3" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">清华镜像</div>
          <el-switch v-model="form.configure_mirror" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- Host selection -->
      <div class="form-label" style="margin-top:14px">选择目标主机</div>
      <el-table :data="onlineHosts" style="width:100%" border class="host-table"
        @selection-change="onHostChange" ref="hostTableRef">
        <el-table-column type="selection" width="50" align="center" />
        <el-table-column label="主机名" min-width="120">
          <template #default="{ row }">
            <div>
              <b>{{ row.name }}</b>
              <div class="host-ip">{{ row.hostname }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'online' ? 'success' : 'info'" size="small">
              {{ row.status === 'online' ? '在线' : '离线' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>

      <!-- Deploy button -->
      <div style="text-align:center;margin-top:16px">
        <el-button type="primary" size="large" @click="handleDeploy" :loading="deploying" :disabled="!canDeploy">
          <el-icon><Download /></el-icon>
          开始安装
        </el-button>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed } from 'vue'
import { Refresh, Download } from '@element-plus/icons-vue'

const props = defineProps({
  form: { type: Object, required: true },
  versions: { type: Array, default: () => [] },
  onlineHosts: { type: Array, default: () => [] },
  deploying: { type: Boolean, default: false },
  syncing: { type: Boolean, default: false }
})

const emit = defineEmits(['deploy', 'sync'])

const selectedHostIds = ref([])

const canDeploy = computed(() =>
  props.form.version &&
  props.form.install_path &&
  selectedHostIds.value.length > 0
)

const onHostChange = (rows) => {
  selectedHostIds.value = rows.map(r => r.id)
}

const handleDeploy = () => {
  emit('deploy', {
    version: props.form.version,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
    configure_mirror: props.form.configure_mirror,
    host_ids: selectedHostIds.value
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #67c23a; }
.card-header {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 16px; font-weight: 600; color: #303133;
}
.deploy-form { padding: 10px 0 0; }
.form-label { color: #606266; font-size: 13px; margin-bottom: 6px; font-weight: 500; }

.host-table { border-radius: 8px; overflow: hidden; }
.host-table :deep(.el-table__header th) { background: #f5f7fa !important; font-weight: 600; }
.host-ip { color: #909399; font-size: 12px; }
</style>
