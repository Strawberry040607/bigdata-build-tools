<template>
  <el-card class="deploy-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span>Zookeeper 集群部署</span>
        <el-button size="small" @click="$emit('sync')" :loading="syncing">
          <el-icon><Refresh /></el-icon> 同步版本
        </el-button>
      </div>
    </template>

    <div class="deploy-form">
      <!-- Row 1: Version + Path + Port + Env -->
      <el-row :gutter="16">
        <el-col :span="7">
          <div class="form-label">Zookeeper 版本</div>
          <el-select v-model="form.version" placeholder="选择版本" filterable style="width:100%">
            <el-option v-for="v in versions" :key="v.version"
              :label="`ZK ${v.version}${v.is_latest ? ' (最新)' : ''}`"
              :value="v.version" />
          </el-select>
        </el-col>
        <el-col :span="7">
          <div class="form-label">安装路径</div>
          <el-input v-model="form.install_path" placeholder="/opt/module/zookeeper" />
        </el-col>
        <el-col :span="4">
          <div class="form-label">客户端端口</div>
          <el-input-number v-model="form.client_port" :min="1024" :max="65535" style="width:100%" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">tickTime</div>
          <el-input-number v-model="form.tick_time" :min="1000" :step="1000" style="width:100%" />
        </el-col>
        <el-col :span="3">
          <div class="form-label">环境变量</div>
          <el-switch v-model="form.set_env" style="margin-top:6px" />
        </el-col>
      </el-row>

      <!-- Mode indicator -->
      <div class="mode-bar">
        <el-tag :type="modeTagType" size="large" effect="dark">
          {{ modeText }}
        </el-tag>
        <span class="mode-hint" v-if="selectedCount > 0">
          已选 {{ selectedCount }} 台主机
          <template v-if="selectedCount >= 2">
            , 建议奇数节点 (3/5/7)
          </template>
        </span>
        <el-tag v-if="selectedCount > 0 && selectedCount % 2 === 0" type="warning" size="small" style="margin-left:8px">
          偶数节点不建议
        </el-tag>
      </div>

      <!-- Node Assignment Table -->
      <el-table :data="hostRows" style="width:100%" border class="role-table">
        <el-table-column label="选中" width="60" align="center">
          <template #default="{ row }">
            <el-checkbox v-model="row.selected" @change="onSelectionChange(row)" />
          </template>
        </el-table-column>
        <el-table-column label="主机" min-width="160">
          <template #default="{ row }">
            <div>
              <b>{{ row.name }}</b>
              <div class="host-ip">{{ row.hostname }}</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="myid" width="120" align="center">
          <template #default="{ row }">
            <el-input-number
              v-model="row.myid"
              :min="1" :max="255"
              :disabled="!row.selected"
              size="small"
              style="width:90px"
            />
          </template>
        </el-table-column>
        <el-table-column label="角色" min-width="120">
          <template #default="{ row }">
            <el-tag v-if="row.selected" type="success" size="small">
              ZK Node (myid={{ row.myid }})
            </el-tag>
            <span v-else class="text-muted">未选中</span>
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

// 构建主机行数据
const hostRows = ref([])

watch(() => props.onlineHosts, (hosts) => {
  hostRows.value = hosts.map((h, idx) => ({
    id: h.id, name: h.name, hostname: h.hostname,
    selected: false,
    myid: idx + 1  // 默认按顺序分配 myid
  }))
}, { immediate: true })

// 选中/取消时自动重排 myid
const onSelectionChange = (changedRow) => {
  if (changedRow.selected) {
    // 自动分配下一个可用的 myid
    const usedIds = hostRows.value.filter(r => r.selected && r !== changedRow).map(r => r.myid)
    let nextId = 1
    while (usedIds.includes(nextId)) nextId++
    changedRow.myid = nextId
  }
}

// 计算属性
const selectedCount = computed(() => hostRows.value.filter(r => r.selected).length)

const modeText = computed(() => {
  if (selectedCount.value === 0) return '请选择主机'
  if (selectedCount.value === 1) return 'Standalone 模式'
  return `集群模式 (${selectedCount.value} 节点)`
})

const modeTagType = computed(() => {
  if (selectedCount.value === 0) return 'info'
  if (selectedCount.value === 1) return 'warning'
  return 'success'
})

const canDeploy = computed(() => {
  if (!props.form.version || !props.form.install_path || selectedCount.value === 0) return false
  // 检查 myid 唯一性
  const selectedRows = hostRows.value.filter(r => r.selected)
  const myids = selectedRows.map(r => r.myid)
  return myids.length === new Set(myids).size
})

// 构建请求并触发部署
const handleDeploy = () => {
  const nodes = hostRows.value
    .filter(r => r.selected)
    .map(r => ({ host_id: r.id, myid: r.myid }))

  // 检查 myid 唯一性
  const myids = nodes.map(n => n.myid)
  if (myids.length !== new Set(myids).size) {
    ElMessage.warning('myid 不能重复，请检查')
    return
  }

  emit('deploy', {
    version: props.form.version,
    install_path: props.form.install_path,
    set_env: props.form.set_env,
    client_port: props.form.client_port,
    tick_time: props.form.tick_time,
    init_limit: props.form.init_limit || 10,
    sync_limit: props.form.sync_limit || 5,
    data_dir: props.form.data_dir || '',
    nodes
  })
}
</script>

<style scoped>
.deploy-card { border-top: 3px solid #67c23a; }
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
.text-muted { color:#c0c4cc; font-size:12px; }
</style>
