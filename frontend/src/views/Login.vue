<template>
  <div class="login-page">
    <div class="login-card">
      <!-- Logo -->
      <div class="login-logo">
        <el-icon :size="42" color="#409EFF"><DataAnalysis /></el-icon>
        <h1>集群部署工具</h1>
        <p class="sub">Hadoop Cluster Deployer</p>
      </div>

      <!-- 初始化模式 -->
      <template v-if="initialized === false">
        <el-alert
          title="首次使用，请创建管理员账户"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 20px"
        />
        <el-form
          ref="setupFormRef"
          :model="setupForm"
          :rules="setupRules"
          @submit.prevent="handleSetup"
        >
          <el-form-item prop="username">
            <el-input
              v-model="setupForm.username"
              placeholder="管理员用户名"
              prefix-icon="User"
              size="large"
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="setupForm.password"
              type="password"
              placeholder="设置密码（至少 6 位）"
              prefix-icon="Lock"
              size="large"
              show-password
            />
          </el-form-item>
          <el-form-item prop="confirmPassword">
            <el-input
              v-model="setupForm.confirmPassword"
              type="password"
              placeholder="确认密码"
              prefix-icon="Lock"
              size="large"
              show-password
              @keyup.enter="handleSetup"
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            style="width: 100%"
            @click="handleSetup"
          >
            创建管理员并登录
          </el-button>
        </el-form>
      </template>

      <!-- 登录模式 -->
      <template v-else-if="initialized === true">
        <el-form
          ref="loginFormRef"
          :model="loginForm"
          :rules="loginRules"
          @submit.prevent="handleLogin"
        >
          <el-form-item prop="username">
            <el-input
              v-model="loginForm.username"
              placeholder="用户名"
              prefix-icon="User"
              size="large"
            />
          </el-form-item>
          <el-form-item prop="password">
            <el-input
              v-model="loginForm.password"
              type="password"
              placeholder="密码"
              prefix-icon="Lock"
              size="large"
              show-password
              @keyup.enter="handleLogin"
            />
          </el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            style="width: 100%"
            @click="handleLogin"
          >
            登 录
          </el-button>
        </el-form>
      </template>

      <!-- 加载中 -->
      <div v-else class="loading-state">
        <el-icon class="is-loading" :size="32"><Loading /></el-icon>
        <p>正在连接服务器...</p>
      </div>
    </div>

    <!-- 底部 -->
    <div class="login-footer">
      Hadoop Cluster Deployer &copy; {{ new Date().getFullYear() }}
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const loading = ref(false)
const initialized = ref(null)

// ===== Login form =====
const loginFormRef = ref(null)
const loginForm = reactive({ username: '', password: '' })
const loginRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

// ===== Setup form =====
const setupFormRef = ref(null)
const setupForm = reactive({ username: '', password: '', confirmPassword: '' })
const validateConfirm = (rule, value, callback) => {
  if (value !== setupForm.password) {
    callback(new Error('两次密码不一致'))
  } else {
    callback()
  }
}
const setupRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 2, message: '用户名至少 2 个字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请设置密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' },
  ],
}

// ===== Actions =====
async function handleLogin() {
  const valid = await loginFormRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await authStore.login(loginForm.username, loginForm.password)
    ElMessage.success('登录成功')
    router.replace('/')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}

async function handleSetup() {
  const valid = await setupFormRef.value?.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    await authStore.setup(setupForm.username, setupForm.password)
    ElMessage.success('管理员创建成功，已自动登录')
    router.replace('/')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || '初始化失败')
  } finally {
    loading.value = false
  }
}

// ===== Init =====
onMounted(async () => {
  // 如果已登录，直接跳转
  if (authStore.isLoggedIn) {
    const valid = await authStore.verify()
    if (valid) {
      router.replace('/')
      return
    }
  }
  await authStore.checkStatus()
  initialized.value = authStore.initialized
})
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
}

.login-card {
  width: 400px;
  padding: 40px 36px 32px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.login-logo {
  text-align: center;
  margin-bottom: 32px;
}

.login-logo h1 {
  margin: 12px 0 0;
  font-size: 22px;
  color: #303133;
}

.login-logo .sub {
  margin: 4px 0 0;
  font-size: 12px;
  color: #909399;
}

.loading-state {
  text-align: center;
  padding: 32px 0;
  color: #909399;
}

.loading-state p {
  margin-top: 12px;
}

.login-footer {
  margin-top: 24px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.4);
}
</style>
