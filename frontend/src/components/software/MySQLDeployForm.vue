<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header"><span>MySQL 部署</span></div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: 版本 + 端口 + 密码 -->
      <el-row :gutter="16">
        <el-col :span="4">
          <div class="form-label">MySQL 版本</div>
          <el-select v-model="form.version" style="width:100%">
            <el-option label="8.0 (默认)" value="8.0" />
            <el-option label="5.7" value="5.7" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <div class="form-label">端口</div>
          <el-input-number v-model="form.port" :min="1024" :max="65535" style="width:100%" />
        </el-col>
        <el-col :span="5">
          <div class="form-label">root 密码</div>
          <el-input v-model="form.root_password" type="password" show-password placeholder="root" />
        </el-col>
        <el-col :span="5">
          <div class="form-label">数据目录</div>
          <el-input v-model="form.data_dir" placeholder="/var/lib/mysql" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">字符集</div>
          <el-select v-model="form.charset" style="width:100%">
            <el-option label="utf8mb4" value="utf8mb4" />
            <el-option label="utf8" value="utf8" />
            <el-option label="latin1" value="latin1" />
          </el-select>
        </el-col>
        <el-col :span="3">
          <div class="form-label">远程访问</div>
          <el-switch v-model="form.allow_remote" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- 主机选择 -->
      <div class="form-label" style="margin-top:14px">目标主机</div>
      <el-table :data="hostRows" style="width:100%" border class="host-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.selected" />
          </template>
        </el-table-column>
        <el-table-column label="主机" min-width="160">
          <template #default="{ row }">
            <div><b>{{ row.name }}</b></div>
            <div class="host-ip">{{ row.hostname }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="80" align="center">
          <template #default="{ row }">
            <el-tag type="success" size="small" effect="dark" v-if="row.selected">已选</el-tag>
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
import { Upload } from '@element-plus/icons-vue'

const props = defineProps({
  form: { type: Object, required: true },
  onlineHosts: { type: Array, default: () => [] },
  deploying: { type: Boolean, default: false }
})

const emit = defineEmits(['deploy'])

const hostRows = ref([])

watch(() => props.onlineHosts, (hosts) => {
  hostRows.value = hosts.map(h => ({
    id: h.id, name: h.name, hostname: h.hostname,
    selected: false
  }))
}, { immediate: true })

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)

const canDeploy = computed(() =>
  props.form.version && props.form.root_password && selectedCount.value > 0
)

const handleDeploy = () => {
  const host_ids = hostRows.value.filter(r => r.selected).map(r => r.id)
  emit('deploy', {
    host_ids,
    version: props.form.version,
    root_password: props.form.root_password,
    port: props.form.port,
    data_dir: props.form.data_dir,
    bind_address: props.form.bind_address || '0.0.0.0',
    charset: props.form.charset,
    allow_remote: props.form.allow_remote,
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #00bcd4; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.deploy-form { padding:10px 0 0; }
.form-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }
.host-table { border-radius:8px; overflow:hidden; margin-top:6px; }
.host-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.host-ip { color:#909399; font-size:12px; }
.text-muted { color:#c0c4cc; font-size:12px; }
</style>
