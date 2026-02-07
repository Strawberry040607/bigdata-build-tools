<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header"><span>Redis 部署</span></div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: 端口 + 密码 + 绑定地址 -->
      <el-row :gutter="16">
        <el-col :span="4">
          <div class="form-label">端口</div>
          <el-input-number v-model="form.port" :min="1024" :max="65535" style="width:100%" />
        </el-col>
        <el-col :span="6">
          <div class="form-label">访问密码</div>
          <el-input v-model="form.password" type="password" show-password placeholder="留空则不设密码" />
        </el-col>
        <el-col :span="5">
          <div class="form-label">绑定地址</div>
          <el-input v-model="form.bind_address" placeholder="0.0.0.0" />
        </el-col>
        <el-col :span="5">
          <div class="form-label">最大内存</div>
          <el-input v-model="form.maxmemory" placeholder="如 256mb, 1gb (空=不限)" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">淘汰策略</div>
          <el-select v-model="form.maxmemory_policy" style="width:100%">
            <el-option label="noeviction" value="noeviction" />
            <el-option label="allkeys-lru" value="allkeys-lru" />
            <el-option label="allkeys-lfu" value="allkeys-lfu" />
            <el-option label="volatile-lru" value="volatile-lru" />
            <el-option label="volatile-lfu" value="volatile-lfu" />
            <el-option label="allkeys-random" value="allkeys-random" />
            <el-option label="volatile-random" value="volatile-random" />
            <el-option label="volatile-ttl" value="volatile-ttl" />
          </el-select>
        </el-col>
      </el-row>

      <!-- Row 2: 数据库数量 + AOF + 保护模式 -->
      <el-row :gutter="16" style="margin-top:14px">
        <el-col :span="4">
          <div class="form-label">数据库数量</div>
          <el-input-number v-model="form.databases" :min="1" :max="256" style="width:100%" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">AOF 持久化</div>
          <el-switch v-model="form.appendonly" style="margin-top:6px" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">保护模式</div>
          <el-switch v-model="form.protected_mode" style="margin-top:6px" />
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

const canDeploy = computed(() => selectedCount.value > 0)

const handleDeploy = () => {
  const host_ids = hostRows.value.filter(r => r.selected).map(r => r.id)
  emit('deploy', {
    host_ids,
    port: props.form.port,
    password: props.form.password,
    bind_address: props.form.bind_address || '0.0.0.0',
    maxmemory: props.form.maxmemory,
    maxmemory_policy: props.form.maxmemory_policy,
    databases: props.form.databases,
    appendonly: props.form.appendonly,
    protected_mode: props.form.protected_mode,
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #e74c3c; }
.card-header { display:flex; justify-content:space-between; align-items:center; font-size:16px; font-weight:600; color:#303133; }
.deploy-form { padding:10px 0 0; }
.form-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }
.host-table { border-radius:8px; overflow:hidden; margin-top:6px; }
.host-table :deep(.el-table__header th) { background:#f5f7fa !important; font-weight:600; }
.host-ip { color:#909399; font-size:12px; }
.text-muted { color:#c0c4cc; font-size:12px; }
</style>
