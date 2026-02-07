<template>
  <!-- 登录页: 全屏，无侧边栏 -->
  <router-view v-if="$route.name === 'Login'" />

  <!-- 主布局: 有侧边栏 -->
  <el-container v-else class="app-container">
    <!-- 侧边栏 -->
    <el-aside width="220px" class="sidebar">
      <div class="logo">
        <el-icon size="28"><DataAnalysis /></el-icon>
        <span>集群部署工具</span>
      </div>
      
      <el-menu
        :default-active="$route.path"
        router
        background-color="#1d1e1f"
        text-color="#fff"
        active-text-color="#409EFF"
      >
        <el-menu-item index="/">
          <el-icon><Odometer /></el-icon>
          <span>仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/hosts">
          <el-icon><Monitor /></el-icon>
          <span>主机管理</span>
        </el-menu-item>
        <el-menu-item index="/terminal">
          <el-icon><Platform /></el-icon>
          <span>终端</span>
        </el-menu-item>
        <el-menu-item index="/batch-install">
          <el-icon><SetUp /></el-icon>
          <span>组件安装</span>
        </el-menu-item>
        <el-sub-menu index="cat-base">
          <template #title>
            <el-icon><Cpu /></el-icon>
            <span>基础环境</span>
          </template>
          <el-menu-item index="/env-init">环境初始化</el-menu-item>
          <el-menu-item index="/software/jdk">JDK</el-menu-item>
          <el-menu-item index="/software/anaconda">Anaconda</el-menu-item>
        </el-sub-menu>
        <el-sub-menu index="cat-bigdata">
          <template #title>
            <el-icon><DataAnalysis /></el-icon>
            <span>大数据</span>
          </template>
          <el-menu-item index="/software/hadoop">Hadoop</el-menu-item>
          <el-menu-item index="/software/spark">Spark</el-menu-item>
          <el-menu-item index="/software/flink">Flink</el-menu-item>
          <el-menu-item index="/software/zookeeper">Zookeeper</el-menu-item>
          <el-menu-item index="/software/flume">Flume</el-menu-item>
          <el-menu-item index="/software/kafka">Kafka</el-menu-item>
          <el-menu-item index="/software/hbase">HBase</el-menu-item>
        </el-sub-menu>
        <el-sub-menu index="cat-database">
          <template #title>
            <el-icon><Coin /></el-icon>
            <span>数据库</span>
          </template>
          <el-menu-item index="/software/mysql">MySQL</el-menu-item>
          <el-menu-item index="/software/redis">Redis</el-menu-item>
        </el-sub-menu>
        <el-menu-item index="/uninstall">
          <el-icon><Delete /></el-icon>
          <span>卸载中心</span>
        </el-menu-item>
        <el-menu-item index="/tasks">
          <el-icon><List /></el-icon>
          <span>任务中心</span>
        </el-menu-item>
        <el-menu-item index="/settings">
          <el-icon><Setting /></el-icon>
          <span>系统设置</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    
    <!-- 主内容区 -->
    <el-container>
      <el-header class="header">
        <div class="header-title">
          <h2>{{ $route.meta.title || 'Hadoop Cluster Deployer' }}</h2>
        </div>
        <div class="header-actions">
          <span class="user-info">{{ user?.username }}</span>
          <el-button type="primary" size="small" @click="checkHealth">
            <el-icon><Connection /></el-icon>
            检查服务
          </el-button>
          <el-button size="small" @click="handleLogout">
            <el-icon><SwitchButton /></el-icon>
            退出
          </el-button>
        </div>
      </el-header>
      
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { useAuthStore } from './stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const user = computed(() => authStore.user)

const checkHealth = async () => {
  try {
    const res = await axios.get('/api/health')
    if (res.data.status === 'healthy') {
      ElMessage.success('服务运行正常')
    }
  } catch (error) {
    ElMessage.error('服务连接失败')
  }
}

const handleLogout = () => {
  authStore.logout()
  router.push('/login')
  ElMessage.success('已退出登录')
}
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

html, body, #app {
  height: 100%;
  font-family: 'Helvetica Neue', Helvetica, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', Arial, sans-serif;
}

.app-container {
  height: 100%;
}

.sidebar {
  background-color: #1d1e1f;
  box-shadow: 2px 0 6px rgba(0, 0, 0, 0.1);
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: #409EFF;
  font-size: 16px;
  font-weight: bold;
  border-bottom: 1px solid #2d2e2f;
}

.el-menu {
  border-right: none;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
  padding: 0 20px;
}

.header-title h2 {
  font-size: 18px;
  font-weight: 500;
  color: #303133;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-info {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
}

.main-content {
  background-color: #f5f7fa;
  padding: 20px;
  flex: 1;
  overflow-y: auto;
}
</style>
