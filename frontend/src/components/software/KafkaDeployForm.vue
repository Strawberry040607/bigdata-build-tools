<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Kafka 集群部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: 版本 + 路径 + Zookeeper + 环境变量 -->
      <el-row :gutter="16">
        <el-col :span="6">
          <div class="form-label">Kafka 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" filterable style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`Kafka ${v.version}${v.is_latest ? ' (最新)' : ''}`"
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
          <div class="form-label">默认分区数</div>
          <el-input-number v-model="form.num_partitions" :min="1" style="width:100%" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- 说明 -->
      <div class="mode-bar">
        <el-tag type="danger" size="large" effect="dark">
          Broker 集群 ({{ selectedCount }} 节点)
        </el-tag>
        <span class="mode-hint">
          每台主机部署一个 Kafka Broker，需提前部署 Zookeeper；每个 Broker 的 ID 必须唯一
        </span>
      </div>

      <!-- 节点 + broker.id 分配 -->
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
        <el-table-column label="Broker ID" width="160">
          <template #default="{ row }">
            <el-input-number v-model="row.broker_id" :min="0" :max="1000"
              :disabled="!row.selected" size="small" style="width:120px" />
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="120">
          <template #default="{ row }">
            <el-tag v-if="row.selected" type="danger" size="small">Broker #{{ row.broker_id }}</el-tag>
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
import { ElMessage } from 'element-plus'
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
    selected: false, broker_id: idx
  }))
}, { immediate: true })

const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)

const canDeploy = computed(() => {
  if (!props.form.version || selectedCount.value === 0) return false
  // Check broker_id uniqueness
  const ids = hostRows.value.filter(r => r.selected).map(r => r.broker_id)
  return new Set(ids).size === ids.length
})

const handleDeploy = () => {
  const nodes = hostRows.value
    .filter(r => r.selected)
    .map(r => ({ host_id: r.id, broker_id: r.broker_id }))

  // Double-check uniqueness
  const ids = nodes.map(n => n.broker_id)
  if (new Set(ids).size !== ids.length) {
    ElMessage.warning('Broker ID 不能重复')
    return
  }

  emit('deploy', {
    version: props.form.version,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
    nodes,
    zookeeper_connect: props.form.zookeeper_connect,
    num_partitions: props.form.num_partitions,
    log_dirs: props.form.log_dirs || '',
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #e53935; }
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
