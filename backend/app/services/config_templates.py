"""
配置文件默认模板
每个软件的每个配置文件的常用属性预设，带中文描述
用户打开配置页时，合并模板 + 远程已有配置
"""

# ==================== Hadoop ====================

HADOOP_CORE_SITE = [
    {"name": "fs.defaultFS", "value": "hdfs://localhost:9000", "description": "HDFS 默认文件系统地址"},
    {"name": "hadoop.tmp.dir", "value": "/opt/module/hadoop/tmp", "description": "Hadoop 临时目录"},
    {"name": "hadoop.http.staticuser.user", "value": "root", "description": "HDFS Web UI 静态用户"},
    {"name": "io.file.buffer.size", "value": "131072", "description": "文件缓冲区大小 (bytes)"},
]

HADOOP_HDFS_SITE = [
    {"name": "dfs.replication", "value": "1", "description": "HDFS 副本数"},
    {"name": "dfs.namenode.http-address", "value": "0.0.0.0:9870", "description": "NameNode Web UI 地址"},
    {"name": "dfs.namenode.name.dir", "value": "file:///opt/module/hadoop/data/namenode", "description": "NameNode 数据目录"},
    {"name": "dfs.datanode.data.dir", "value": "file:///opt/module/hadoop/data/datanode", "description": "DataNode 数据目录"},
    {"name": "dfs.permissions.enabled", "value": "false", "description": "是否启用权限检查"},
    {"name": "dfs.blocksize", "value": "134217728", "description": "HDFS 块大小 (bytes, 默认 128MB)"},
    {"name": "dfs.namenode.secondary.http-address", "value": "0.0.0.0:9868", "description": "SecondaryNameNode Web UI"},
]

HADOOP_YARN_SITE = [
    {"name": "yarn.nodemanager.aux-services", "value": "mapreduce_shuffle", "description": "NodeManager 辅助服务"},
    {"name": "yarn.resourcemanager.hostname", "value": "localhost", "description": "ResourceManager 主机名"},
    {"name": "yarn.nodemanager.resource.memory-mb", "value": "4096", "description": "NodeManager 可用内存 (MB)"},
    {"name": "yarn.nodemanager.resource.cpu-vcores", "value": "4", "description": "NodeManager 可用 CPU 核数"},
    {"name": "yarn.scheduler.maximum-allocation-mb", "value": "4096", "description": "单个容器最大内存 (MB)"},
    {"name": "yarn.scheduler.minimum-allocation-mb", "value": "512", "description": "单个容器最小内存 (MB)"},
    {"name": "yarn.nodemanager.env-whitelist", "value": "JAVA_HOME,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,HADOOP_CONF_DIR,CLASSPATH_PREPEND_DISTCACHE,HADOOP_YARN_HOME,HADOOP_HOME,PATH,LANG,TZ", "description": "环境变量白名单"},
]

HADOOP_MAPRED_SITE = [
    {"name": "mapreduce.framework.name", "value": "yarn", "description": "MapReduce 框架 (local/yarn)"},
    {"name": "mapreduce.application.classpath", "value": "$HADOOP_HOME/share/hadoop/mapreduce/*:$HADOOP_HOME/share/hadoop/mapreduce/lib/*", "description": "MapReduce Classpath"},
    {"name": "mapreduce.map.memory.mb", "value": "1024", "description": "Map 任务内存 (MB)"},
    {"name": "mapreduce.reduce.memory.mb", "value": "1024", "description": "Reduce 任务内存 (MB)"},
    {"name": "mapreduce.map.java.opts", "value": "-Xmx768m", "description": "Map JVM 参数"},
    {"name": "mapreduce.reduce.java.opts", "value": "-Xmx768m", "description": "Reduce JVM 参数"},
]

# ==================== Spark ====================

SPARK_DEFAULTS = [
    {"name": "spark.master", "value": "local[*]", "description": "Spark Master 地址 (local[*]/spark://host:7077/yarn)"},
    {"name": "spark.driver.memory", "value": "1g", "description": "Driver 内存"},
    {"name": "spark.executor.memory", "value": "1g", "description": "Executor 内存"},
    {"name": "spark.executor.cores", "value": "2", "description": "每个 Executor 核数"},
    {"name": "spark.serializer", "value": "org.apache.spark.serializer.KryoSerializer", "description": "序列化器"},
    {"name": "spark.eventLog.enabled", "value": "true", "description": "是否启用事件日志"},
    {"name": "spark.eventLog.dir", "value": "file:///tmp/spark-events", "description": "事件日志目录"},
    {"name": "spark.sql.shuffle.partitions", "value": "200", "description": "Shuffle 分区数"},
]

# ==================== Flink ====================

FLINK_CONF = [
    {"name": "jobmanager.rpc.address", "value": "localhost", "description": "JobManager RPC 地址"},
    {"name": "jobmanager.rpc.port", "value": "6123", "description": "JobManager RPC 端口"},
    {"name": "jobmanager.bind-host", "value": "0.0.0.0", "description": "JobManager 绑定地址"},
    {"name": "jobmanager.memory.process.size", "value": "1600m", "description": "JobManager 进程内存"},
    {"name": "taskmanager.bind-host", "value": "0.0.0.0", "description": "TaskManager 绑定地址"},
    {"name": "taskmanager.memory.process.size", "value": "1728m", "description": "TaskManager 进程内存"},
    {"name": "taskmanager.numberOfTaskSlots", "value": "1", "description": "每个 TaskManager 的 Slot 数"},
    {"name": "parallelism.default", "value": "1", "description": "默认并行度"},
    {"name": "rest.port", "value": "8081", "description": "Web UI 端口"},
    {"name": "rest.bind-address", "value": "0.0.0.0", "description": "Web UI 绑定地址"},
]

# ==================== Zookeeper ====================

ZK_ZOO_CFG = [
    {"name": "tickTime", "value": "2000", "description": "基本时间单位 (毫秒)"},
    {"name": "initLimit", "value": "10", "description": "初始同步超时 (tickTime 倍数)"},
    {"name": "syncLimit", "value": "5", "description": "同步超时 (tickTime 倍数)"},
    {"name": "dataDir", "value": "/opt/module/zookeeper/data", "description": "数据目录"},
    {"name": "clientPort", "value": "2181", "description": "客户端连接端口"},
    {"name": "admin.serverPort", "value": "8888", "description": "管理服务端口"},
    {"name": "4lw.commands.whitelist", "value": "stat,ruok,conf,isro,mntr,srvr", "description": "四字命令白名单"},
]

# ==================== Kafka ====================

KAFKA_SERVER = [
    {"name": "broker.id", "value": "0", "description": "Broker 唯一 ID"},
    {"name": "listeners", "value": "PLAINTEXT://:9092", "description": "监听地址"},
    {"name": "advertised.listeners", "value": "PLAINTEXT://localhost:9092", "description": "对外广告地址"},
    {"name": "num.network.threads", "value": "3", "description": "网络线程数"},
    {"name": "num.io.threads", "value": "8", "description": "IO 线程数"},
    {"name": "log.dirs", "value": "/opt/module/kafka/kafka-logs", "description": "日志数据目录"},
    {"name": "num.partitions", "value": "1", "description": "默认分区数"},
    {"name": "offsets.topic.replication.factor", "value": "1", "description": "偏移量 Topic 副本数"},
    {"name": "log.retention.hours", "value": "168", "description": "日志保留时间 (小时)"},
    {"name": "log.segment.bytes", "value": "1073741824", "description": "日志段大小 (bytes)"},
    {"name": "zookeeper.connect", "value": "localhost:2181", "description": "ZooKeeper 连接地址"},
    {"name": "zookeeper.connection.timeout.ms", "value": "18000", "description": "ZK 连接超时 (毫秒)"},
]

# ==================== HBase ====================

HBASE_SITE = [
    {"name": "hbase.cluster.distributed", "value": "true", "description": "是否启用分布式模式"},
    {"name": "hbase.rootdir", "value": "hdfs://localhost:8020/hbase", "description": "HBase 数据根目录"},
    {"name": "hbase.zookeeper.quorum", "value": "localhost", "description": "ZooKeeper 集群地址"},
    {"name": "hbase.zookeeper.property.clientPort", "value": "2181", "description": "ZK 客户端端口"},
    {"name": "hbase.master", "value": "localhost:16000", "description": "HBase Master 地址"},
    {"name": "hbase.master.info.port", "value": "16010", "description": "Master Web UI 端口"},
    {"name": "hbase.regionserver.info.port", "value": "16030", "description": "RegionServer Web UI 端口"},
    {"name": "hbase.tmp.dir", "value": "/opt/module/hbase/data/tmp", "description": "临时目录"},
    {"name": "hbase.unsafe.stream.capability.enforce", "value": "false", "description": "关闭流能力检查 (本地文件系统需要)"},
]

# ==================== 统一索引 ====================

TEMPLATES = {
    "hadoop": {
        "core-site.xml": HADOOP_CORE_SITE,
        "hdfs-site.xml": HADOOP_HDFS_SITE,
        "yarn-site.xml": HADOOP_YARN_SITE,
        "mapred-site.xml": HADOOP_MAPRED_SITE,
    },
    "spark": {
        "spark-defaults.conf": SPARK_DEFAULTS,
    },
    "flink": {
        "flink-conf.yaml": FLINK_CONF,
    },
    "zookeeper": {
        "zoo.cfg": ZK_ZOO_CFG,
    },
    "kafka": {
        "server.properties": KAFKA_SERVER,
    },
    "hbase": {
        "hbase-site.xml": HBASE_SITE,
    },
}


def get_template(software_type: str, config_file: str) -> list[dict]:
    """获取指定软件配置文件的模板"""
    return [dict(p) for p in TEMPLATES.get(software_type, {}).get(config_file, [])]


def merge_with_template(software_type: str, config_file: str, remote_props: list[dict]) -> list[dict]:
    """合并模板和远程配置: 远程有的用远程值, 远程没有的用模板默认值(标记 source=template)"""
    template = get_template(software_type, config_file)
    remote_map = {p["name"]: p for p in remote_props}
    result = []

    # 先按模板顺序放
    seen = set()
    for t in template:
        name = t["name"]
        seen.add(name)
        if name in remote_map:
            result.append({**t, "value": remote_map[name]["value"], "source": "remote"})
        else:
            result.append({**t, "source": "template"})

    # 再放远程有但模板没有的
    for p in remote_props:
        if p["name"] not in seen:
            result.append({**p, "source": "remote"})

    return result
