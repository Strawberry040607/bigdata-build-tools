<template>
  <div class="page">
    <!-- 步骤条 -->
    <el-card>
      <el-steps :active="step" finish-status="success" align-center>
        <el-step title="选择主机" />
        <el-step title="选择组件" />
        <el-step title="配置参数" />
        <el-step title="确认执行" />
      </el-steps>
    </el-card>

    <!-- 步骤 1: 选择主机 -->
    <el-card v-if="step === 0" style="margin-top:16px">
      <template #header><div class="card-header"><span>选择目标主机</span></div></template>
      <el-table :data="onlineHosts" style="width:100%" @selection-change="onHostSelect">
        <el-table-column type="selection" width="50" />
        <el-table-column label="主机" min-width="160">
          <template #default="{ row }">
            <b>{{ row.name }}</b>
            <div class="sub-text">{{ row.hostname }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="80" align="center">
          <template #default="{ row }">
            <el-tag type="success" size="small" effect="dark">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="CPU" min-width="80" align="center">
          <template #default="{ row }">{{ row.cpu_usage != null ? row.cpu_usage + '%' : '-' }}</template>
        </el-table-column>
        <el-table-column label="内存" min-width="80" align="center">
          <template #default="{ row }">
            {{ row.memory_used && row.memory_total ? Math.round(row.memory_used/row.memory_total*100) + '%' : '-' }}
          </template>
        </el-table-column>
      </el-table>
      <div class="step-actions">
        <el-button type="primary" @click="goToStep1" :disabled="selectedHosts.length === 0">
          下一步: 选择组件 (已选 {{ selectedHosts.length }} 台)
        </el-button>
      </div>
    </el-card>

    <!-- 步骤 2: 选择组件并排序 -->
    <el-card v-if="step === 1" style="margin-top:16px">
      <template #header><div class="card-header"><span>选择要安装的组件 (勾选后可拖拽排序)</span></div></template>

      <div class="comp-grid">
        <div v-for="comp in availableComponents" :key="comp.type"
          class="comp-card" :class="{ selected: isSelected(comp.type), installed: isInstalled(comp.type) }"
          @click="toggleComponent(comp.type)">
          <el-icon size="28" :color="comp.color"><component :is="comp.icon" /></el-icon>
          <div class="comp-name">{{ comp.name }}</div>
          <div class="comp-desc">{{ comp.desc }}</div>
          <el-tag v-if="isInstalled(comp.type)" type="warning" size="small" class="installed-badge">
            已安装
          </el-tag>
          <el-icon v-if="isSelected(comp.type)" class="comp-check" color="#67c23a"><CircleCheckFilled /></el-icon>
        </div>
      </div>

      <div v-if="selectedComponents.length > 0" class="order-section">
        <div class="order-title">安装顺序 (已按依赖关系自动排序，可拖拽微调):</div>
        <div class="order-list">
          <div v-for="(comp, idx) in selectedComponents" :key="comp.type"
            class="order-item" draggable="true"
            @dragstart="onDragStart(idx)" @dragover.prevent @drop="onDrop(idx)">
            <span class="order-num">{{ idx + 1 }}</span>
            <el-icon :color="comp.color"><component :is="comp.icon" /></el-icon>
            <span>{{ comp.name }}</span>
            <el-tag v-if="isInstalled(comp.type)" type="warning" size="small">已安装</el-tag>
            <el-icon class="drag-handle"><Rank /></el-icon>
          </div>
        </div>
      </div>

      <div class="step-actions">
        <el-button @click="step = 0">上一步</el-button>
        <el-button type="primary" @click="step = 2" :disabled="selectedComponents.length === 0">
          下一步: 配置参数 (已选 {{ selectedComponents.length }} 个)
        </el-button>
      </div>
    </el-card>

    <!-- 步骤 3: 配置每个组件参数 -->
    <el-card v-if="step === 2" style="margin-top:16px">
      <template #header><div class="card-header"><span>组件配置</span></div></template>

      <el-collapse v-model="activeConfigPanels">
        <el-collapse-item v-for="(comp, idx) in selectedComponents" :key="comp.type" :name="comp.type"
          :title="`${idx + 1}. ${comp.name}`">
          <ComponentConfig :type="comp.type" :configs="configs" :versions="versionData" />
        </el-collapse-item>
      </el-collapse>

      <div class="step-actions">
        <el-button @click="step = 1">上一步</el-button>
        <el-button type="primary" @click="goToConfirm">下一步: 确认</el-button>
      </div>
    </el-card>

    <!-- 步骤 4: 确认执行 -->
    <el-card v-if="step === 3" style="margin-top:16px">
      <template #header><div class="card-header"><span>确认安装计划</span></div></template>

      <div class="confirm-section">
        <div class="confirm-block">
          <div class="confirm-title">目标主机 ({{ selectedHosts.length }} 台)</div>
          <el-tag v-for="h in selectedHosts" :key="h.id" style="margin:2px">{{ h.name }} ({{ h.hostname }})</el-tag>
        </div>

        <div class="confirm-block">
          <div class="confirm-title">安装顺序 ({{ selectedComponents.length }} 个组件)</div>
          <div v-for="(comp, idx) in selectedComponents" :key="comp.type" class="confirm-comp">
            <span class="order-num">{{ idx + 1 }}</span>
            <el-icon :color="comp.color"><component :is="comp.icon" /></el-icon>
            <b>{{ comp.name }}</b>
            <span class="sub-text" style="margin-left:8px">{{ getConfigSummary(comp.type) }}</span>
            <el-tag v-if="isInstalled(comp.type)" type="warning" size="small" style="margin-left:8px">重新安装</el-tag>
          </div>
        </div>

        <el-alert type="info" :closable="false" style="margin-top:12px"
          :title="`将创建 ${selectedComponents.length * selectedHosts.length} 个任务，按组件顺序依次执行`" />
      </div>

      <div class="step-actions">
        <el-button @click="step = 2">上一步</el-button>
        <el-popconfirm title="确认开始安装？" @confirm="executeInstall">
          <template #reference>
            <el-button type="primary" size="large" :loading="installing">
              开始安装
            </el-button>
          </template>
        </el-popconfirm>
      </div>
    </el-card>

    <!-- 任务列表 -->
    <TaskList v-if="step === 3" ref="taskListRef" style="margin-top:16px" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { CircleCheckFilled, Rank } from '@element-plus/icons-vue'
import { Coffee, DataAnalysis, Connection, Coin, Monitor, Cpu } from '@element-plus/icons-vue'
import { softwareApi, hostApi } from '../api'
import TaskList from '../components/software/TaskList.vue'
import ComponentConfig from '../components/batch/ComponentConfig.vue'

// ==================== 数据 ====================
const step = ref(0)
const hosts = ref([])
const selectedHosts = ref([])
const installing = ref(false)
const taskListRef = ref(null)
const dragIdx = ref(-1)
const installedSoftware = ref([])

// 版本数据集中管理
const versionData = ref({
  hadoop: [], spark: [], flink: [], zookeeper: [],
  anaconda: [], flume: [], kafka: [], hbase: [],
})

// 可用组件定义
const availableComponents = [
  { type: 'jdk', name: 'JDK', desc: 'Java 运行环境 (必装)', icon: Coffee, color: '#e6a23c', category: '基础环境' },
  { type: 'anaconda', name: 'Anaconda', desc: 'Python 科学计算环境', icon: Cpu, color: '#44a833', category: '基础环境' },
  { type: 'hadoop', name: 'Hadoop', desc: 'HDFS + YARN + MapReduce', icon: DataAnalysis, color: '#409eff', category: '大数据' },
  { type: 'zookeeper', name: 'Zookeeper', desc: '分布式协调服务', icon: Connection, color: '#67c23a', category: '大数据' },
  { type: 'spark', name: 'Spark', desc: '内存计算引擎', icon: DataAnalysis, color: '#ff6f00', category: '大数据' },
  { type: 'flink', name: 'Flink', desc: '流批一体计算引擎', icon: DataAnalysis, color: '#e91e63', category: '大数据' },
  { type: 'kafka', name: 'Kafka', desc: '分布式消息队列', icon: Connection, color: '#231f20', category: '大数据' },
  { type: 'flume', name: 'Flume', desc: '日志采集系统', icon: Monitor, color: '#4db6ac', category: '大数据' },
  { type: 'hbase', name: 'HBase', desc: '分布式列式数据库', icon: DataAnalysis, color: '#c62828', category: '大数据' },
  { type: 'mysql', name: 'MySQL', desc: '关系型数据库', icon: Coin, color: '#00bcd4', category: '数据库' },
  { type: 'redis', name: 'Redis', desc: '内存键值数据库', icon: Coin, color: '#d32f2f', category: '数据库' },
]

// ==================== 安装顺序 (依赖关系) ====================
// 数字越小越先安装; 选中组件时自动按此顺序排列
const INSTALL_PRIORITY = {
  jdk: 1,         // 所有组件的基础依赖
  mysql: 2,       // 数据库，Hive 等元数据存储
  zookeeper: 3,   // Kafka / HBase / Hadoop HA 依赖
  hadoop: 4,      // 核心平台 (HDFS + YARN)
  hbase: 5,       // 依赖 Hadoop + ZK
  kafka: 6,       // 依赖 ZK
  spark: 7,       // 依赖 YARN
  flink: 8,       // 依赖 YARN
  flume: 9,       // Hadoop HDFS sink
  anaconda: 10,   // 独立
  redis: 11,      // 独立
}

// 已选组件（按依赖顺序自动排列）
const selectedComponentTypes = ref([])
const selectedComponents = computed(() =>
  selectedComponentTypes.value.map(t => availableComponents.find(c => c.type === t)).filter(Boolean)
)

// 推荐版本: 基于 Hadoop 3.3.6 生态兼容性
const configs = ref({
  jdk: { vendor: 'temurin', version: '8', install_path: '/opt/module/jdk', set_env: true },
  anaconda: { version: '', install_path: '/opt/module/anaconda3', configure_mirror: true },
  hadoop: { version: '3.3.6', install_path: '/opt/module/hadoop' },
  zookeeper: { version: '3.8.4', install_path: '/opt/module/zookeeper' },
  spark: { version: '3.5.1', install_path: '/opt/module/spark', deploy_mode: 'yarn' },
  flink: { version: '1.18.1', install_path: '/opt/module/flink', deploy_mode: 'yarn' },
  kafka: { version: '3.6.2', install_path: '/opt/module/kafka', zookeeper_connect: 'localhost:2181', num_partitions: 1 },
  flume: { version: '1.11.0', install_path: '/opt/module/flume' },
  hbase: { version: '2.5.8', install_path: '/opt/module/hbase', zookeeper_connect: 'localhost:2181' },
  mysql: { version: '8.0', port: 3306, root_password: 'root', allow_remote: true },
  redis: { port: 6379, password: '', bind_address: '0.0.0.0', appendonly: true },
})

// 配置面板全部展开
const activeConfigPanels = computed(() => selectedComponentTypes.value)
const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

// ==================== 已安装检测 ====================
const installedTypesOnHosts = computed(() => {
  if (!selectedHosts.value.length) return new Set()
  const hostIds = new Set(selectedHosts.value.map(h => h.id))
  // 软件类型 -> 安装了该软件的 host_id 集合
  const typeHostMap = {}
  for (const sw of installedSoftware.value) {
    if (hostIds.has(sw.host_id)) {
      if (!typeHostMap[sw.software_type]) typeHostMap[sw.software_type] = new Set()
      typeHostMap[sw.software_type].add(sw.host_id)
    }
  }
  // 在所有选中主机上都安装了的类型
  const result = new Set()
  for (const [type, hosts] of Object.entries(typeHostMap)) {
    if (hosts.size >= hostIds.size) result.add(type)
  }
  return result
})

const isInstalled = (type) => installedTypesOnHosts.value.has(type)

// ==================== 方法 ====================
const onHostSelect = (rows) => { selectedHosts.value = rows }
const isSelected = (type) => selectedComponentTypes.value.includes(type)

const toggleComponent = (type) => {
  const idx = selectedComponentTypes.value.indexOf(type)
  if (idx >= 0) {
    selectedComponentTypes.value.splice(idx, 1)
  } else {
    // 插入后按依赖优先级自动排序
    selectedComponentTypes.value.push(type)
    selectedComponentTypes.value.sort(
      (a, b) => (INSTALL_PRIORITY[a] ?? 99) - (INSTALL_PRIORITY[b] ?? 99)
    )
  }
}

// 进入步骤1时加载已安装信息
const goToStep1 = async () => {
  step.value = 1
  try {
    installedSoftware.value = await softwareApi.getAllInstalled()
  } catch { /* ignore */ }
}

// 拖拽排序
const onDragStart = (idx) => { dragIdx.value = idx }
const onDrop = (targetIdx) => {
  if (dragIdx.value < 0 || dragIdx.value === targetIdx) return
  const arr = selectedComponentTypes.value
  const item = arr.splice(dragIdx.value, 1)[0]
  arr.splice(targetIdx, 0, item)
  dragIdx.value = -1
}

const getConfigSummary = (type) => {
  const c = configs.value[type]
  const summaries = {
    jdk: () => `${c.vendor} JDK ${c.version}`,
    anaconda: () => `Anaconda ${c.version || '未选版本'}`,
    hadoop: () => `Hadoop ${c.version || '未选版本'}`,
    spark: () => `Spark ${c.version || '未选版本'} (${c.deploy_mode})`,
    flink: () => `Flink ${c.version || '未选版本'} (${c.deploy_mode})`,
    zookeeper: () => `ZK ${c.version || '未选版本'}`,
    kafka: () => `Kafka ${c.version || '未选版本'}`,
    flume: () => `Flume ${c.version || '未选版本'}`,
    hbase: () => `HBase ${c.version || '未选版本'}`,
    mysql: () => `MySQL ${c.version} port=${c.port}`,
    redis: () => `Redis port=${c.port}`,
  }
  return (summaries[type] || (() => ''))()
}

// 校验: 需要版本的组件必须已选版本
const NEEDS_VERSION = ['hadoop', 'spark', 'flink', 'zookeeper', 'anaconda', 'flume', 'kafka', 'hbase']
const goToConfirm = () => {
  const missing = selectedComponents.value
    .filter(c => NEEDS_VERSION.includes(c.type) && !configs.value[c.type]?.version)
    .map(c => c.name)
  if (missing.length > 0) {
    ElMessage.warning(`以下组件未选择版本: ${missing.join('、')}，请先选择版本`)
    return
  }
  step.value = 3
}

const executeInstall = async () => {
  installing.value = true
  try {
    const payload = {
      host_ids: selectedHosts.value.map(h => h.id),
      components: selectedComponents.value.map(comp => ({
        type: comp.type,
        config: configs.value[comp.type]
      }))
    }
    const result = await softwareApi.batchInstall(payload)
    ElMessage.success(result.message)
    taskListRef.value?.loadTasks()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '创建任务失败')
  } finally {
    installing.value = false
  }
}

// ==================== 加载数据 ====================
// 如果推荐版本不在列表中，回退到列表中最新版本
const ensureVersion = (key, versionList) => {
  if (!versionList.length) return
  const current = configs.value[key]?.version
  const exists = versionList.some(v => v.version === current)
  if (!exists && configs.value[key]) {
    // 优先用 is_latest 标记的版本，否则取第一个（最新）
    const latest = versionList.find(v => v.is_latest) || versionList[0]
    configs.value[key].version = latest.version
  }
}

onMounted(async () => {
  const [h, hadoop, spark, flink, zk, anaconda, flume, kafka, hbase] = await Promise.all([
    hostApi.list().catch(() => []),
    softwareApi.getHadoopVersions().catch(() => []),
    softwareApi.getSparkVersions().catch(() => []),
    softwareApi.getFlinkVersions().catch(() => []),
    softwareApi.getZookeeperVersions().catch(() => []),
    softwareApi.getAnacondaVersions().catch(() => []),
    softwareApi.getFlumeVersions().catch(() => []),
    softwareApi.getKafkaVersions().catch(() => []),
    softwareApi.getHBaseVersions().catch(() => []),
  ])
  hosts.value = h
  versionData.value = { hadoop, spark, flink, zookeeper: zk, anaconda, flume, kafka, hbase }

  // 校验推荐版本是否存在于已爬取的列表中，不存在则回退
  ensureVersion('hadoop', hadoop)
  ensureVersion('spark', spark)
  ensureVersion('flink', flink)
  ensureVersion('zookeeper', zk)
  ensureVersion('anaconda', anaconda)
  ensureVersion('flume', flume)
  ensureVersion('kafka', kafka)
  ensureVersion('hbase', hbase)
})
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:0; }
.card-header { font-weight:600; }
.sub-text { color:#909399; font-size:12px; }
.step-actions { display:flex; justify-content:center; gap:12px; margin-top:20px; }

/* 组件选择网格 */
.comp-grid { display:grid; grid-template-columns:repeat(4, 1fr); gap:14px; }
.comp-card {
  display:flex; flex-direction:column; align-items:center; gap:6px;
  padding:20px 12px; border:2px solid #ebeef5; border-radius:10px;
  cursor:pointer; transition:all 0.2s; position:relative;
  background:#fafafa;
}
.comp-card:hover { border-color:#c0c4cc; background:#fff; }
.comp-card.selected { border-color:#409eff; background:#ecf5ff; }
.comp-card.installed { background:#fdf6ec; }
.comp-card.installed:not(.selected) { border-color:#e6a23c55; }
.comp-name { font-weight:600; font-size:15px; color:#303133; }
.comp-desc { font-size:12px; color:#909399; text-align:center; }
.comp-check { position:absolute; top:8px; right:8px; }
.installed-badge { position:absolute; top:8px; left:8px; }

/* 安装顺序排列 */
.order-section { margin-top:20px; }
.order-title { font-weight:600; margin-bottom:10px; color:#303133; }
.order-list { display:flex; gap:10px; flex-wrap:wrap; }
.order-item {
  display:flex; align-items:center; gap:8px;
  padding:8px 14px; border:1px solid #dcdfe6; border-radius:8px;
  background:#fff; cursor:grab; user-select:none;
  transition:box-shadow 0.2s;
}
.order-item:active { cursor:grabbing; box-shadow:0 2px 8px rgba(0,0,0,0.15); }
.order-num {
  display:inline-flex; align-items:center; justify-content:center;
  width:22px; height:22px; border-radius:50%;
  background:#409eff; color:#fff; font-size:12px; font-weight:600;
}
.drag-handle { color:#c0c4cc; margin-left:4px; }

/* 确认 */
.confirm-section { display:flex; flex-direction:column; gap:16px; }
.confirm-title { font-weight:600; margin-bottom:8px; color:#303133; }
.confirm-comp { display:flex; align-items:center; gap:8px; padding:6px 0; }
</style>
