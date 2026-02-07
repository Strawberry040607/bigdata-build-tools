"""
Software Management Pydantic Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# ==================== JDK ====================

class JDKVersion(BaseModel):
    vendor: str = Field(..., description="发行版: temurin, oracle, graalvm")
    vendor_name: str = Field(..., description="发行版显示名称")
    version: str = Field(..., description="JDK 版本: 8, 11, 17, 21")
    full_version: str = Field(..., description="完整版本号")
    download_url: str = Field(..., description="下载地址")
    is_lts: bool = Field(default=False, description="是否为 LTS 版本")


class JDKInstallRequest(BaseModel):
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    vendor: str = Field(..., description="JDK 发行版")
    version: str = Field(..., description="JDK 版本")
    install_path: str = Field(default="/opt/module/jdk", description="安装路径")
    set_env: bool = Field(default=True, description="是否配置环境变量")


# ==================== Software Version (DB-backed) ====================

class SoftwareVersionResponse(BaseModel):
    id: int
    software_type: str
    version: str
    release_date: Optional[str]
    download_url: str
    download_url_aarch64: Optional[str]
    is_latest: int
    scraped_at: datetime

    class Config:
        from_attributes = True


# ==================== Hadoop ====================

class HostRoleAssignment(BaseModel):
    """Single host with assigned roles"""
    host_id: int
    roles: List[str]  # ["namenode", "secondarynamenode", "datanode", "resourcemanager", "nodemanager"]


class HadoopDeployRequest(BaseModel):
    """Schema for Hadoop cluster deployment"""
    version: str = Field(..., description="Hadoop 版本, 如 3.4.2")
    install_path: str = Field(default="/opt/module/hadoop", description="安装路径")
    set_env: bool = Field(default=True, description="配置 HADOOP_HOME")
    host_roles: List[HostRoleAssignment] = Field(..., min_length=1, description="主机角色分配")
    replication: int = Field(default=3, ge=1, le=10, description="HDFS 副本数")
    namenode_port: int = Field(default=9870, description="NameNode Web UI 端口")
    config_overrides: Dict[str, Any] = Field(default={}, description="自定义配置覆盖")


# ==================== Zookeeper ====================

class ZookeeperNodeAssignment(BaseModel):
    """单个 Zookeeper 节点分配"""
    host_id: int
    myid: int = Field(..., ge=1, le=255, description="Zookeeper 节点 myid (1-255)")


class ZookeeperDeployRequest(BaseModel):
    """Zookeeper 集群部署请求"""
    version: str = Field(..., description="Zookeeper 版本, 如 3.8.4")
    install_path: str = Field(default="/opt/module/zookeeper", description="安装路径")
    set_env: bool = Field(default=True, description="配置 ZK_HOME 环境变量")
    nodes: List[ZookeeperNodeAssignment] = Field(..., min_length=1, description="节点分配 (myid)")
    client_port: int = Field(default=2181, description="客户端连接端口")
    tick_time: int = Field(default=2000, description="tickTime (毫秒)")
    init_limit: int = Field(default=10, description="initLimit (tick 数)")
    sync_limit: int = Field(default=5, description="syncLimit (tick 数)")
    data_dir: str = Field(default="", description="数据目录 (空则默认 install_path/data)")


# ==================== Spark ====================

class SparkNodeAssignment(BaseModel):
    """Spark 节点角色分配"""
    host_id: int
    role: str = Field(..., description="节点角色: master / worker / all")


class SparkDeployRequest(BaseModel):
    """Spark 集群部署请求"""
    version: str = Field(..., description="Spark 版本, 如 3.5.4")
    install_path: str = Field(default="/opt/module/spark", description="安装路径")
    set_env: bool = Field(default=True, description="配置 SPARK_HOME")
    deploy_mode: str = Field(default="standalone", description="部署模式: standalone / yarn / local")
    nodes: List[SparkNodeAssignment] = Field(..., min_length=1, description="节点角色分配")
    worker_cores: int = Field(default=0, ge=0, description="Worker CPU 核数 (0=全部)")
    worker_memory: str = Field(default="", description="Worker 内存 (如 2g, 空=默认)")
    history_server: bool = Field(default=True, description="启动 History Server")


# ==================== Flink ====================

class FlinkNodeAssignment(BaseModel):
    """Flink 节点角色分配"""
    host_id: int
    role: str = Field(..., description="节点角色: jobmanager / taskmanager / all")


class FlinkDeployRequest(BaseModel):
    """Flink 集群部署请求"""
    version: str = Field(..., description="Flink 版本")
    install_path: str = Field(default="/opt/module/flink", description="安装路径")
    set_env: bool = Field(default=True, description="配置 FLINK_HOME")
    deploy_mode: str = Field(default="standalone", description="部署模式: standalone / yarn / local")
    nodes: List[FlinkNodeAssignment] = Field(..., min_length=1, description="节点角色分配")
    taskmanager_slots: int = Field(default=0, ge=0, description="TaskManager slot 数 (0=自动)")
    taskmanager_memory: str = Field(default="", description="TaskManager 内存 (如 1728m)")
    jobmanager_memory: str = Field(default="", description="JobManager 内存 (如 1600m)")


# ==================== Flume ====================

class FlumeDeployRequest(BaseModel):
    """Flume Agent 部署请求"""
    version: str = Field(..., description="Flume 版本")
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    install_path: str = Field(default="/opt/module/flume", description="安装路径")
    set_env: bool = Field(default=True, description="配置 FLUME_HOME")


# ==================== Kafka ====================

class KafkaNodeAssignment(BaseModel):
    """Kafka Broker 节点分配"""
    host_id: int
    broker_id: int = Field(..., ge=0, le=1000, description="Broker ID (集群内唯一)")


class KafkaDeployRequest(BaseModel):
    """Kafka 集群部署请求"""
    version: str = Field(..., description="Kafka 版本")
    install_path: str = Field(default="/opt/module/kafka", description="安装路径")
    set_env: bool = Field(default=True, description="配置 KAFKA_HOME")
    nodes: List[KafkaNodeAssignment] = Field(..., min_length=1, description="Broker 节点分配")
    zookeeper_connect: str = Field(default="localhost:2181", description="Zookeeper 连接串")
    num_partitions: int = Field(default=1, ge=1, description="默认分区数")
    log_dirs: str = Field(default="", description="日志目录 (空则默认 install_path/kafka-logs)")


# ==================== HBase ====================

class HBaseNodeAssignment(BaseModel):
    """HBase 节点角色分配"""
    host_id: int
    role: str = Field(..., description="节点角色: master / regionserver / all")


class HBaseDeployRequest(BaseModel):
    """HBase 集群部署请求"""
    version: str = Field(..., description="HBase 版本")
    install_path: str = Field(default="/opt/module/hbase", description="安装路径")
    set_env: bool = Field(default=True, description="配置 HBASE_HOME")
    nodes: List[HBaseNodeAssignment] = Field(..., min_length=1, description="节点角色分配")
    zookeeper_connect: str = Field(default="localhost:2181", description="Zookeeper 连接串")
    use_external_zk: bool = Field(default=True, description="使用外部 Zookeeper")


# ==================== Anaconda ====================

class AnacondaDeployRequest(BaseModel):
    """Anaconda 部署请求"""
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    version: str = Field(..., description="Anaconda 版本, 如 2024.10-1")
    install_path: str = Field(default="/opt/module/anaconda3", description="安装路径")
    set_env: bool = Field(default=True, description="配置 conda 环境变量")
    configure_mirror: bool = Field(default=True, description="配置国内镜像源 (清华)")


# ==================== MySQL ====================

class MySQLDeployRequest(BaseModel):
    """MySQL 部署请求"""
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    version: str = Field(default="8.0", description="MySQL 版本 (apt 安装时为大版本号)")
    root_password: str = Field(default="root", description="root 用户密码")
    port: int = Field(default=3306, ge=1024, le=65535, description="MySQL 端口")
    data_dir: str = Field(default="/var/lib/mysql", description="数据目录")
    bind_address: str = Field(default="0.0.0.0", description="绑定地址")
    charset: str = Field(default="utf8mb4", description="默认字符集")
    allow_remote: bool = Field(default=True, description="允许远程 root 访问")


# ==================== Redis ====================

class RedisDeployRequest(BaseModel):
    """Redis 部署请求"""
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    port: int = Field(default=6379, ge=1024, le=65535, description="Redis 端口")
    password: str = Field(default="", description="requirepass 密码 (空=不设密码)")
    bind_address: str = Field(default="0.0.0.0", description="绑定地址")
    maxmemory: str = Field(default="", description="最大内存限制 (如 256mb, 1gb, 空=不限制)")
    maxmemory_policy: str = Field(default="noeviction", description="内存淘汰策略")
    databases: int = Field(default=16, ge=1, le=128, description="数据库数量")
    appendonly: bool = Field(default=True, description="启用 AOF 持久化")
    protected_mode: bool = Field(default=False, description="保护模式")


# ==================== 环境初始化 ====================

class HostInitMapping(BaseModel):
    """环境初始化中的单个主机配置"""
    host_id: int
    hostname_to_set: str = Field(..., description="要设置的主机名 (写入 /etc/hostname)")


class EnvInitRequest(BaseModel):
    """集群环境初始化请求"""
    hosts: List[HostInitMapping] = Field(..., min_length=1, description="主机列表及对应主机名")
    configure_hosts_file: bool = Field(default=True, description="配置 /etc/hosts")
    configure_hostname: bool = Field(default=True, description="设置主机名")
    configure_ssh_keys: bool = Field(default=True, description="配置 SSH 免密登录")
    disable_firewall: bool = Field(default=True, description="关闭防火墙")
    disable_selinux: bool = Field(default=True, description="关闭 SELinux")


# ==================== 批量安装 ====================

class BatchComponentConfig(BaseModel):
    """批量安装中单个组件的配置"""
    type: str = Field(..., description="组件类型: jdk/hadoop/zookeeper/spark/mysql")
    config: Dict[str, Any] = Field(default={}, description="组件配置参数")


class BatchInstallRequest(BaseModel):
    """批量组件安装请求"""
    host_ids: List[int] = Field(..., min_length=1, description="目标主机 ID 列表")
    components: List[BatchComponentConfig] = Field(..., min_length=1, description="组件列表 (按顺序安装)")


# ==================== Installed Software ====================

class InstalledSoftwareResponse(BaseModel):
    id: int
    host_id: int
    software_type: str
    name: str
    version: str
    vendor: Optional[str]
    install_path: str
    env_configured: int
    service_status: Optional[str] = ""
    installed_at: datetime

    class Config:
        from_attributes = True
