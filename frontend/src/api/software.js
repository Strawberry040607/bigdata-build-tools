/**
 * 软件管理 API — 版本查询、部署、卸载、设置
 */
import api from './client'

export const softwareApi = {
  // ── JDK ──
  getJDKVersions: () => api.get('/software/jdk/versions'),
  installJDK: (data) => api.post('/software/jdk/install', data),
  getInstalledJDK: (hostId) => api.get(`/software/jdk/installed/${hostId}`),

  // ── 已安装软件 ──
  getAllInstalled: () => api.get('/software/installed'),
  backfillInstalled: () => api.post('/software/installed/backfill'),

  // ── 任务管理 ──
  getSoftwareTasks: (status) => api.get('/software/tasks', { params: { status } }),
  cancelTask: (taskId) => api.post(`/software/task/${taskId}/cancel`),
  deleteTask: (taskId) => api.delete(`/software/task/${taskId}`),
  clearFinishedTasks: () => api.delete('/software/tasks/clear'),

  // ── 版本同步 ──
  syncVersions: () => api.post('/software/versions/sync'),

  // ── Hadoop ──
  getHadoopVersions: () => api.get('/software/hadoop/versions'),
  deployHadoop: (data) => api.post('/software/hadoop/deploy', data),

  // ── Zookeeper ──
  getZookeeperVersions: () => api.get('/software/zookeeper/versions'),
  deployZookeeper: (data) => api.post('/software/zookeeper/deploy', data),

  // ── Spark ──
  getSparkVersions: () => api.get('/software/spark/versions'),
  deploySpark: (data) => api.post('/software/spark/deploy', data),

  // ── Flink ──
  getFlinkVersions: () => api.get('/software/flink/versions'),
  deployFlink: (data) => api.post('/software/flink/deploy', data),

  // ── Flume ──
  getFlumeVersions: () => api.get('/software/flume/versions'),
  deployFlume: (data) => api.post('/software/flume/deploy', data),

  // ── Kafka ──
  getKafkaVersions: () => api.get('/software/kafka/versions'),
  deployKafka: (data) => api.post('/software/kafka/deploy', data),

  // ── HBase ──
  getHBaseVersions: () => api.get('/software/hbase/versions'),
  deployHBase: (data) => api.post('/software/hbase/deploy', data),

  // ── MySQL ──
  deployMySQL: (data) => api.post('/software/mysql/deploy', data),

  // ── Anaconda ──
  getAnacondaVersions: () => api.get('/software/anaconda/versions'),
  deployAnaconda: (data) => api.post('/software/anaconda/deploy', data),

  // ── Redis ──
  deployRedis: (data) => api.post('/software/redis/deploy', data),

  // ── 环境初始化 & 批量安装 ──
  envInit: (data) => api.post('/software/env/init', data),
  batchInstall: (data) => api.post('/software/batch-install', data),

  // ── 设置 ──
  getDownloaderSettings: () => api.get('/software/settings/downloader'),
  updateDownloaderSettings: (data) => api.put('/software/settings/downloader', data),
  getDeployUser: () => api.get('/software/settings/deploy-user'),
  updateDeployUser: (data) => api.put('/software/settings/deploy-user', data),
  getMirrorSettings: () => api.get('/software/settings/mirrors'),
  updateMirrorSettings: (data) => api.put('/software/settings/mirrors', data),

  // ── 卸载 ──
  uninstallSoftware: (installedId) => api.post('/software/uninstall', { installed_id: installedId }),

  // ── 服务启停 ──
  serviceControl: (installedId, action) => api.post('/software/service-control', { installed_id: installedId, action }),

  // ── 配置管理 ──
  getConfigFiles: (softwareType) => api.get('/config/files', { params: { software_type: softwareType } }),
  readConfig: (hostId, softwareType, configFile) => api.get('/config/read', { params: { host_id: hostId, software_type: softwareType, config_file: configFile } }),
  writeConfig: (data) => api.post('/config/write', data),
}
