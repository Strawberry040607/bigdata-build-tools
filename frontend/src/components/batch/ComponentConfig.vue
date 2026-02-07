<template>
  <!-- JDK -->
  <el-row v-if="type === 'jdk'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">发行版</div>
      <el-select v-model="configs.jdk.vendor" style="width:100%">
        <el-option label="Eclipse Temurin" value="temurin" />
        <el-option label="Oracle OpenJDK" value="oracle" />
        <el-option label="GraalVM CE" value="graalvm" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.jdk.version" style="width:100%">
        <el-option label="JDK 8" value="8" />
        <el-option label="JDK 11" value="11" />
        <el-option label="JDK 17" value="17" />
        <el-option label="JDK 21" value="21" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.jdk.install_path" />
    </el-col>
  </el-row>

  <!-- Anaconda -->
  <el-row v-else-if="type === 'anaconda'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.anaconda.version" filterable style="width:100%">
        <el-option v-for="v in versions.anaconda" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.anaconda.install_path" />
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">配置清华镜像</div>
      <el-switch v-model="configs.anaconda.configure_mirror" style="margin-top:6px" />
    </el-col>
  </el-row>

  <!-- Hadoop -->
  <el-row v-else-if="type === 'hadoop'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.hadoop.version" filterable style="width:100%">
        <el-option v-for="v in versions.hadoop" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.hadoop.install_path" />
    </el-col>
  </el-row>

  <!-- Zookeeper -->
  <el-row v-else-if="type === 'zookeeper'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.zookeeper.version" filterable style="width:100%">
        <el-option v-for="v in versions.zookeeper" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.zookeeper.install_path" />
    </el-col>
  </el-row>

  <!-- Spark -->
  <el-row v-else-if="type === 'spark'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.spark.version" filterable style="width:100%">
        <el-option v-for="v in versions.spark" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.spark.install_path" />
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">部署模式</div>
      <el-select v-model="configs.spark.deploy_mode" style="width:100%">
        <el-option label="Standalone" value="standalone" />
        <el-option label="YARN (推荐)" value="yarn" />
        <el-option label="Local" value="local" />
      </el-select>
    </el-col>
  </el-row>

  <!-- Flink -->
  <el-row v-else-if="type === 'flink'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.flink.version" filterable style="width:100%">
        <el-option v-for="v in versions.flink" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.flink.install_path" />
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">部署模式</div>
      <el-select v-model="configs.flink.deploy_mode" style="width:100%">
        <el-option label="Standalone" value="standalone" />
        <el-option label="YARN (推荐)" value="yarn" />
        <el-option label="Local" value="local" />
      </el-select>
    </el-col>
  </el-row>

  <!-- Kafka -->
  <el-row v-else-if="type === 'kafka'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.kafka.version" filterable style="width:100%">
        <el-option v-for="v in versions.kafka" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.kafka.install_path" />
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">ZK 连接串</div>
      <el-input v-model="configs.kafka.zookeeper_connect" placeholder="localhost:2181" />
    </el-col>
  </el-row>

  <!-- Flume -->
  <el-row v-else-if="type === 'flume'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.flume.version" filterable style="width:100%">
        <el-option v-for="v in versions.flume" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.flume.install_path" />
    </el-col>
  </el-row>

  <!-- HBase -->
  <el-row v-else-if="type === 'hbase'" :gutter="16">
    <el-col :span="8">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.hbase.version" filterable style="width:100%">
        <el-option v-for="v in versions.hbase" :key="v.version"
          :label="`${v.version}${v.is_latest ? ' (最新)' : ''}`" :value="v.version" />
      </el-select>
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">安装路径</div>
      <el-input v-model="configs.hbase.install_path" />
    </el-col>
    <el-col :span="8">
      <div class="cfg-label">ZK 连接串</div>
      <el-input v-model="configs.hbase.zookeeper_connect" placeholder="localhost:2181" />
    </el-col>
  </el-row>

  <!-- MySQL -->
  <el-row v-else-if="type === 'mysql'" :gutter="16">
    <el-col :span="6">
      <div class="cfg-label">版本</div>
      <el-select v-model="configs.mysql.version" style="width:100%">
        <el-option label="8.0" value="8.0" />
        <el-option label="5.7" value="5.7" />
      </el-select>
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">端口</div>
      <el-input-number v-model="configs.mysql.port" :min="1024" :max="65535" style="width:100%" />
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">root 密码</div>
      <el-input v-model="configs.mysql.root_password" type="password" show-password />
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">远程访问</div>
      <el-switch v-model="configs.mysql.allow_remote" style="margin-top:6px" />
    </el-col>
  </el-row>

  <!-- Redis -->
  <el-row v-else-if="type === 'redis'" :gutter="16">
    <el-col :span="6">
      <div class="cfg-label">端口</div>
      <el-input-number v-model="configs.redis.port" :min="1024" :max="65535" style="width:100%" />
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">密码 (空=不设)</div>
      <el-input v-model="configs.redis.password" type="password" show-password placeholder="可选" />
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">绑定地址</div>
      <el-input v-model="configs.redis.bind_address" />
    </el-col>
    <el-col :span="6">
      <div class="cfg-label">AOF 持久化</div>
      <el-switch v-model="configs.redis.appendonly" style="margin-top:6px" />
    </el-col>
  </el-row>
</template>

<script setup>
defineProps({
  type: { type: String, required: true },
  configs: { type: Object, required: true },
  versions: { type: Object, required: true },
})
</script>

<style scoped>
.cfg-label { color:#606266; font-size:13px; margin-bottom:6px; font-weight:500; }
</style>
