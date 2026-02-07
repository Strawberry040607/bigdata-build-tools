import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { title: '登录', public: true }
  },
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('../views/Dashboard.vue'),
    meta: { title: '仪表盘' }
  },
  {
    path: '/hosts',
    name: 'Hosts',
    component: () => import('../views/Hosts.vue'),
    meta: { title: '主机管理' }
  },
  {
    path: '/terminal',
    name: 'Terminal',
    component: () => import('../views/Terminal.vue'),
    meta: { title: '终端' }
  },
  {
    path: '/env-init',
    name: 'EnvInit',
    component: () => import('../views/EnvInit.vue'),
    meta: { title: '环境初始化' }
  },
  {
    path: '/software/jdk',
    name: 'JDK',
    component: () => import('../views/software/JDK.vue'),
    meta: { title: 'JDK 管理' }
  },
  {
    path: '/software/hadoop',
    name: 'Hadoop',
    component: () => import('../views/software/Hadoop.vue'),
    meta: { title: 'Hadoop 管理' }
  },
  {
    path: '/software/zookeeper',
    name: 'Zookeeper',
    component: () => import('../views/software/Zookeeper.vue'),
    meta: { title: 'Zookeeper 管理' }
  },
  {
    path: '/software/spark',
    name: 'Spark',
    component: () => import('../views/software/Spark.vue'),
    meta: { title: 'Spark 管理' }
  },
  {
    path: '/software/flink',
    name: 'Flink',
    component: () => import('../views/software/Flink.vue'),
    meta: { title: 'Flink 管理' }
  },
  {
    path: '/software/flume',
    name: 'Flume',
    component: () => import('../views/software/Flume.vue'),
    meta: { title: 'Flume 管理' }
  },
  {
    path: '/software/kafka',
    name: 'Kafka',
    component: () => import('../views/software/Kafka.vue'),
    meta: { title: 'Kafka 管理' }
  },
  {
    path: '/software/hbase',
    name: 'HBase',
    component: () => import('../views/software/HBase.vue'),
    meta: { title: 'HBase 管理' }
  },
  {
    path: '/software/mysql',
    name: 'MySQL',
    component: () => import('../views/software/MySQL.vue'),
    meta: { title: 'MySQL 管理' }
  },
  {
    path: '/software/anaconda',
    name: 'Anaconda',
    component: () => import('../views/software/Anaconda.vue'),
    meta: { title: 'Anaconda 管理' }
  },
  {
    path: '/software/redis',
    name: 'Redis',
    component: () => import('../views/software/Redis.vue'),
    meta: { title: 'Redis 管理' }
  },
  {
    path: '/batch-install',
    name: 'BatchInstall',
    component: () => import('../views/BatchInstall.vue'),
    meta: { title: '组件安装' }
  },
  {
    path: '/uninstall',
    name: 'Uninstall',
    component: () => import('../views/Uninstall.vue'),
    meta: { title: '卸载中心' }
  },
  {
    path: '/tasks',
    name: 'Tasks',
    component: () => import('../views/Tasks.vue'),
    meta: { title: '任务中心' }
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/Settings.vue'),
    meta: { title: '系统设置' }
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 全局导航守卫 — 未登录时重定向到 /login
router.beforeEach((to) => {
  const token = localStorage.getItem('token')
  const isPublic = to.meta.public === true

  // 未登录 + 非公开页 → 跳登录
  if (!token && !isPublic) {
    return { name: 'Login' }
  }

  // 已登录 + 访问登录页 → 跳首页
  if (token && to.name === 'Login') {
    return { path: '/' }
  }
})

export default router
