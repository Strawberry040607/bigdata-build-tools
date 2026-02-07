<template>
  <el-card v-if="configFiles.length > 0" class="config-card">
    <template #header>
      <div class="card-header">
        <span>配置管理</span>
        <div class="header-actions">
          <el-select v-model="selectedHostId" placeholder="选择主机" size="small" style="width:200px" @change="loadConfig">
            <el-option v-for="h in onlineHosts" :key="h.id" :label="`${h.name} (${h.hostname})`" :value="h.id" />
          </el-select>
        </div>
      </div>
    </template>

    <!-- 配置文件 Tab -->
    <el-tabs v-model="activeTab" @tab-change="loadConfig">
      <el-tab-pane v-for="f in configFiles" :key="f" :label="f" :name="f" />
    </el-tabs>

    <!-- 加载状态 -->
    <div v-if="loading" class="loading-box">
      <el-icon class="is-loading"><Loading /></el-icon> 正在读取远程配置...
    </div>

    <!-- 配置表格 -->
    <div v-else-if="properties.length > 0">
      <div v-if="sourceMessage" class="source-hint">
        <el-tag :type="source === 'remote' ? 'success' : 'warning'" size="small">{{ source === 'remote' ? '远程' : '模板' }}</el-tag>
        <span>{{ sourceMessage }}</span>
      </div>
      <el-table :data="properties" style="width:100%" border size="small">
        <el-table-column label="属性名" prop="name" min-width="250">
          <template #default="{ row }">
            <span :class="{ 'template-name': row.source === 'template' }">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column label="值" min-width="300">
          <template #default="{ row }">
            <el-input v-model="row.value" size="small" :placeholder="row.source === 'template' ? '(默认值)' : ''" @change="row._modified = true" />
          </template>
        </el-table-column>
        <el-table-column label="说明" min-width="200">
          <template #default="{ row }">
            <span class="desc-text">{{ row.description || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="" width="50">
          <template #default="{ $index }">
            <el-button type="danger" link size="small" @click="removeProperty($index)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 添加属性 + 保存 -->
      <div class="actions">
        <el-button size="small" @click="addProperty">
          <el-icon><Plus /></el-icon> 添加属性
        </el-button>
        <el-button type="primary" size="small" :loading="saving" @click="saveConfig">
          <el-icon><Upload /></el-icon> 保存并同步
        </el-button>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="empty-hint">
      选择主机后加载配置
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Loading, Delete, Plus, Upload } from '@element-plus/icons-vue'
import { softwareApi, hostApi } from '../../api'

const props = defineProps({
  softwareFilter: { type: String, required: true }
})

const hosts = ref([])
const configFiles = ref([])
const activeTab = ref('')
const selectedHostId = ref(null)
const properties = ref([])
const loading = ref(false)
const saving = ref(false)
const source = ref('')
const sourceMessage = ref('')
const installPath = ref('')

const onlineHosts = computed(() => hosts.value.filter(h => h.is_agent_managed && h.status === 'online'))

const loadHosts = async () => {
  try { hosts.value = await hostApi.list() } catch { /* */ }
}

const loadConfigFiles = async () => {
  try {
    const r = await softwareApi.getConfigFiles(props.softwareFilter)
    configFiles.value = r.files || []
    if (configFiles.value.length > 0 && !activeTab.value) {
      activeTab.value = configFiles.value[0]
    }
  } catch { /* */ }
}

const loadConfig = async () => {
  if (!selectedHostId.value || !activeTab.value) return
  loading.value = true
  try {
    const r = await softwareApi.readConfig(selectedHostId.value, props.softwareFilter, activeTab.value)
    properties.value = (r.properties || []).map(p => ({ ...p, _modified: false }))
    source.value = r.source || 'template'
    sourceMessage.value = r.message || ''
    installPath.value = r.install_path || ''
  } catch (e) {
    ElMessage.error('读取配置失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    loading.value = false
  }
}

const addProperty = () => {
  properties.value.push({ name: '', value: '', description: '', source: 'custom', _modified: true })
}

const removeProperty = (index) => {
  properties.value.splice(index, 1)
}

const saveConfig = async () => {
  if (!selectedHostId.value || !activeTab.value) {
    ElMessage.warning('请先选择主机')
    return
  }
  // 过滤空属性名
  const validProps = properties.value.filter(p => p.name && p.name.trim())
  if (validProps.length === 0) {
    ElMessage.warning('没有可保存的属性')
    return
  }

  saving.value = true
  try {
    const r = await softwareApi.writeConfig({
      host_id: selectedHostId.value,
      software_type: props.softwareFilter,
      config_file: activeTab.value,
      install_path: installPath.value,
      properties: validProps.map(p => ({ name: p.name, value: p.value })),
    })
    ElMessage.success(r.message || '配置已保存')
  } catch (e) {
    ElMessage.error('保存失败: ' + (e.response?.data?.detail || e.message))
  } finally {
    saving.value = false
  }
}

onMounted(() => { loadHosts(); loadConfigFiles() })
</script>

<style scoped>
.card-header { display:flex; justify-content:space-between; align-items:center; }
.header-actions { display:flex; gap:8px; align-items:center; }
.loading-box { text-align:center; padding:30px; color:#909399; }
.source-hint { margin-bottom:12px; display:flex; gap:8px; align-items:center; font-size:13px; color:#909399; }
.template-name { color:#909399; font-style:italic; }
.desc-text { color:#909399; font-size:12px; }
.actions { margin-top:12px; display:flex; justify-content:space-between; }
.empty-hint { text-align:center; padding:30px; color:#c0c4cc; }
.config-card { margin-bottom:0; }
</style>
