<template>
  <el-card class="install-card" shadow="hover">
    <template #header>
      <div class="card-header"><span>JDK 安装</span></div>
    </template>

    <el-form :model="form" label-width="120px" class="install-form">
      <el-row :gutter="20">
        <el-col :span="8">
          <el-form-item label="JDK 发行版">
            <el-select v-model="form.vendor" placeholder="选择发行版" style="width: 100%;">
              <el-option v-for="v in vendors" :key="v.id" :label="v.name" :value="v.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item label="JDK 版本">
            <el-select v-model="form.version" placeholder="选择版本" style="width: 100%;">
              <el-option v-for="ver in filteredVersions" :key="ver.version"
                :label="`JDK ${ver.version} (${ver.full_version})${ver.is_lts ? ' LTS' : ''}`"
                :value="ver.version" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item label="安装路径">
            <el-input v-model="form.install_path" placeholder="/opt/jdk" />
          </el-form-item>
        </el-col>
      </el-row>
      <el-row :gutter="20">
        <el-col :span="8">
          <el-form-item label="配置环境变量">
            <el-switch v-model="form.set_env" />
            <span class="env-hint">设置 JAVA_HOME 和 PATH</span>
          </el-form-item>
        </el-col>
        <el-col :span="16">
          <el-form-item label="目标主机">
            <el-select v-model="form.host_ids" multiple placeholder="选择要安装 JDK 的主机"
              style="width: 100%;" :loading="hostsLoading">
              <el-option v-for="host in onlineHosts" :key="host.id"
                :label="`${host.name} (${host.hostname})`" :value="host.id">
                <span style="float: left">{{ host.name }}</span>
                <span style="float: right; color: var(--el-text-color-secondary); font-size: 12px;">{{ host.hostname }}</span>
              </el-option>
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
      <el-row>
        <el-col :span="24" style="text-align: center;">
          <el-button type="primary" size="large" @click="$emit('install')" :loading="installing" :disabled="!canInstall">
            <el-icon><Download /></el-icon>
            开始安装
          </el-button>
        </el-col>
      </el-row>
    </el-form>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import { Download } from '@element-plus/icons-vue'

const props = defineProps({
  form: { type: Object, required: true },
  jdkVersions: { type: Array, default: () => [] },
  onlineHosts: { type: Array, default: () => [] },
  hostsLoading: { type: Boolean, default: false },
  installing: { type: Boolean, default: false }
})

defineEmits(['install'])

const vendors = computed(() => {
  const map = {}
  props.jdkVersions.forEach(v => { if (!map[v.vendor]) map[v.vendor] = { id: v.vendor, name: v.vendor_name } })
  return Object.values(map)
})

const filteredVersions = computed(() => {
  if (!props.form.vendor) return []
  return props.jdkVersions.filter(v => v.vendor === props.form.vendor)
})

const canInstall = computed(() => {
  return props.form.vendor && props.form.version && props.form.install_path && props.form.host_ids.length > 0
})
</script>

<style scoped>
.install-card { border-top: 3px solid #e6a23c; }
.card-header { display: flex; justify-content: space-between; align-items: center; font-size: 16px; font-weight: 600; color: #303133; }
.install-form { padding: 10px 0 0; }
.env-hint { margin-left: 10px; color: #909399; font-size: 12px; }
</style>
