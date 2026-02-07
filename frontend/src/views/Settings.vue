<template>
  <div class="page">
    <!-- 部署用户配置 -->
    <el-card>
      <template #header>
        <div class="card-header"><span>部署用户配置</span></div>
      </template>

      <div class="setting-desc">
        所有软件安装、目录归属、服务启动都使用此用户。Agent 以 root 身份执行安装，完成后将目录 chown 给部署用户，服务以该用户身份运行。
      </div>

      <div class="user-config">
        <div class="user-presets">
          <div v-for="u in presetUsers" :key="u.name"
            class="user-card" :class="{ active: deployUser === u.name }"
            @click="selectUser(u.name)">
            <div class="user-name">{{ u.name }}</div>
            <div class="user-desc">{{ u.desc }}</div>
          </div>
          <div class="user-card custom" :class="{ active: isCustomUser }" @click="showCustomInput = true">
            <div class="user-name">自定义</div>
            <div class="user-desc">输入其他用户名</div>
          </div>
        </div>

        <div v-if="showCustomInput || isCustomUser" class="custom-input-row">
          <el-input v-model="customUserName" placeholder="输入用户名 (小写字母/数字/下划线)" style="width:240px" />
          <el-button type="primary" @click="selectUser(customUserName)">确认</el-button>
        </div>

        <div class="current-user">
          当前部署用户：<el-tag type="success" size="large" effect="dark">{{ deployUser }}</el-tag>
          <span class="user-hint" v-if="deployUser === 'root'">root 用户拥有最高权限，环境变量写入全局 /etc/profile.d/</span>
          <span class="user-hint" v-else>目录将 chown 给 {{ deployUser }}，环境变量写入 ~/.bashrc</span>
        </div>
      </div>
    </el-card>

    <!-- 下载工具配置 -->
    <el-card>
      <template #header>
        <div class="card-header"><span>下载工具配置</span></div>
      </template>

      <div class="setting-desc">
        选择 Agent 下载软件包时使用的工具。如果目标主机上没有该工具且开启了自动安装，系统会自动通过包管理器安装。
      </div>

      <div class="dl-grid" v-loading="loading">
        <div v-for="dl in downloaders" :key="dl.id"
          class="dl-card" :class="{ active: preferred === dl.id }"
          @click="selectDownloader(dl.id)">
          <div class="dl-header">
            <span class="dl-name">{{ dl.name }}</span>
            <el-tag v-if="preferred === dl.id" type="success" size="small" effect="dark">当前选择</el-tag>
            <el-tag v-if="dl.auto_install" type="info" size="small">可自动安装</el-tag>
          </div>
          <div class="dl-desc">{{ dl.description }}</div>
          <div class="dl-cmds" v-if="dl.install_cmd && Object.keys(dl.install_cmd).length > 0">
            <span v-for="(cmd, pkg) in dl.install_cmd" :key="pkg" class="dl-cmd">
              <el-tag size="small" type="info">{{ pkg }}</el-tag> {{ cmd }}
            </span>
          </div>
        </div>
      </div>

      <el-divider />

      <div class="auto-install-row">
        <span>自动安装：如果目标主机缺少所选工具，自动通过 apt/yum 安装</span>
        <el-switch v-model="autoInstall" @change="saveSettings" />
      </div>
    </el-card>

    <!-- 下载镜像源配置 -->
    <el-card>
      <template #header>
        <div class="card-header"><span>下载镜像源配置</span></div>
      </template>

      <div class="setting-desc">
        选择软件包的下载镜像源。国内镜像速度更快但版本可能不全，官方源版本最全但速度较慢。切换后立即生效，无需重新同步版本。
      </div>

      <!-- Apache 镜像 -->
      <div class="mirror-section">
        <div class="mirror-title">Apache 镜像 <span class="mirror-hint">Hadoop / Spark / Flink / Zookeeper / Flume / Kafka / HBase</span></div>
        <div class="mirror-grid">
          <div v-for="m in apacheMirrors" :key="m.id"
            class="mirror-card" :class="{ active: apacheMirror === m.id }"
            @click="selectMirror('apache', m.id)">
            <div class="mirror-name">{{ m.name }}</div>
            <div class="mirror-desc">{{ m.desc }}</div>
          </div>
        </div>
      </div>

      <!-- Anaconda 镜像 -->
      <div class="mirror-section">
        <div class="mirror-title">Anaconda 镜像 <span class="mirror-hint">Anaconda3 / Conda</span></div>
        <div class="mirror-grid">
          <div v-for="m in anacondaMirrors" :key="m.id"
            class="mirror-card" :class="{ active: anacondaMirror === m.id }"
            @click="selectMirror('anaconda', m.id)">
            <div class="mirror-name">{{ m.name }}</div>
            <div class="mirror-desc">{{ m.desc }}</div>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { softwareApi } from '../api'

const loading = ref(false)
const preferred = ref('aria2c')
const autoInstall = ref(true)
const downloaders = ref([])

// 部署用户
const deployUser = ref('root')
const customUserName = ref('')
const showCustomInput = ref(false)

// 镜像源
const apacheMirror = ref('archive')
const anacondaMirror = ref('official')
const apacheMirrors = ref([])
const anacondaMirrors = ref([])

const presetUsers = [
  { name: 'root', desc: '最高权限，适合测试环境' },
  { name: 'hadoop', desc: '大数据集群常用用户' },
  { name: 'deployer', desc: '通用部署用户' },
]

const isCustomUser = computed(() => !presetUsers.some(u => u.name === deployUser.value))

const selectUser = async (name) => {
  if (!name || !name.trim()) return
  try {
    const result = await softwareApi.updateDeployUser({ deploy_user: name.trim() })
    deployUser.value = result.deploy_user
    showCustomInput.value = false
    ElMessage.success(result.message)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '设置失败')
  }
}

const loadSettings = async () => {
  loading.value = true
  try {
    const [dlData, userData, mirrorData] = await Promise.all([
      softwareApi.getDownloaderSettings(),
      softwareApi.getDeployUser(),
      softwareApi.getMirrorSettings(),
    ])
    preferred.value = dlData.preferred
    autoInstall.value = dlData.auto_install
    downloaders.value = dlData.downloaders
    deployUser.value = userData.deploy_user
    apacheMirror.value = mirrorData.apache
    anacondaMirror.value = mirrorData.anaconda
    apacheMirrors.value = mirrorData.apache_options
    anacondaMirrors.value = mirrorData.anaconda_options
  } catch (e) {
    ElMessage.error('加载配置失败')
  } finally {
    loading.value = false
  }
}

const selectMirror = async (group, id) => {
  if (group === 'apache') apacheMirror.value = id
  if (group === 'anaconda') anacondaMirror.value = id
  try {
    const result = await softwareApi.updateMirrorSettings({
      apache: apacheMirror.value,
      anaconda: anacondaMirror.value,
    })
    ElMessage.success(result.message)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  }
}

const selectDownloader = async (id) => {
  preferred.value = id
  await saveSettings()
}

const saveSettings = async () => {
  try {
    const result = await softwareApi.updateDownloaderSettings({
      preferred: preferred.value,
      auto_install: autoInstall.value
    })
    ElMessage.success(result.message)
  } catch (e) {
    ElMessage.error('保存失败')
  }
}

onMounted(() => { loadSettings() })
</script>

<style scoped>
.page { display:flex; flex-direction:column; gap:20px; }
.card-header { font-weight:600; }
.setting-desc { color:#606266; font-size:14px; margin-bottom:20px; line-height:1.6; }

.dl-grid { display:grid; grid-template-columns:repeat(2, 1fr); gap:14px; }
.dl-card {
  padding:16px; border:2px solid #ebeef5; border-radius:10px;
  cursor:pointer; transition:all 0.2s; background:#fafafa;
}
.dl-card:hover { border-color:#c0c4cc; background:#fff; }
.dl-card.active { border-color:#409eff; background:#ecf5ff; }

.dl-header { display:flex; align-items:center; gap:8px; margin-bottom:8px; }
.dl-name { font-size:16px; font-weight:600; color:#303133; }
.dl-desc { font-size:13px; color:#606266; margin-bottom:8px; }
.dl-cmds { display:flex; flex-direction:column; gap:4px; }
.dl-cmd { font-size:12px; color:#909399; display:flex; align-items:center; gap:6px; }

.auto-install-row {
  display:flex; justify-content:space-between; align-items:center;
  font-size:14px; color:#303133;
}

/* 部署用户 */
.user-config { display:flex; flex-direction:column; gap:16px; }
.user-presets { display:flex; gap:12px; flex-wrap:wrap; }
.user-card {
  padding:14px 20px; border:2px solid #ebeef5; border-radius:10px;
  cursor:pointer; transition:all 0.2s; background:#fafafa; min-width:140px;
}
.user-card:hover { border-color:#c0c4cc; background:#fff; }
.user-card.active { border-color:#409eff; background:#ecf5ff; }
.user-card.custom { border-style:dashed; }
.user-name { font-size:15px; font-weight:600; color:#303133; }
.user-desc { font-size:12px; color:#909399; margin-top:4px; }
.custom-input-row { display:flex; gap:8px; align-items:center; }
.current-user { display:flex; align-items:center; gap:10px; font-size:14px; color:#303133; }
.user-hint { font-size:12px; color:#909399; }

/* 镜像源 */
.mirror-section { margin-bottom:20px; }
.mirror-section:last-child { margin-bottom:0; }
.mirror-title { font-size:14px; font-weight:600; color:#303133; margin-bottom:10px; }
.mirror-hint { font-size:12px; font-weight:400; color:#909399; margin-left:8px; }
.mirror-grid { display:grid; grid-template-columns:repeat(4, 1fr); gap:12px; }
.mirror-card {
  padding:14px 16px; border:2px solid #ebeef5; border-radius:10px;
  cursor:pointer; transition:all 0.2s; background:#fafafa;
}
.mirror-card:hover { border-color:#c0c4cc; background:#fff; }
.mirror-card.active { border-color:#409eff; background:#ecf5ff; }
.mirror-name { font-size:14px; font-weight:600; color:#303133; }
.mirror-desc { font-size:12px; color:#909399; margin-top:4px; }
</style>
