"""
Database Models
"""
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, Enum, Table
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator
from datetime import datetime
import enum

from app.core.database import Base
from app.core.security import encrypt_value, decrypt_value


class EncryptedString(TypeDecorator):
    """Transparently encrypts/decrypts string values using Fernet."""
    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value != "":
            return encrypt_value(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value != "":
            return decrypt_value(value)
        return value


class EncryptedText(TypeDecorator):
    """Transparently encrypts/decrypts text values using Fernet."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value != "":
            return encrypt_value(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value != "":
            return decrypt_value(value)
        return value


class User(Base):
    """User model - system administrators"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    is_admin = Column(Integer, default=1)  # 1: admin, 0: regular
    created_at = Column(DateTime, default=datetime.utcnow)


class HostStatus(str, enum.Enum):
    """Host connection status"""
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"


class TaskStatus(str, enum.Enum):
    """Task execution status"""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentTaskStatus(str, enum.Enum):
    """Agent task execution status"""
    PENDING = "pending"        # 等待 Agent 获取
    DISPATCHED = "dispatched"  # 已下发给 Agent
    RUNNING = "running"        # Agent 正在执行
    SUCCESS = "success"        # 执行成功
    FAILED = "failed"          # 执行失败
    CANCELLING = "cancelling"  # 用户请求取消，等待 Agent 确认
    CANCELLED = "cancelled"    # Agent 已确认取消


class ClusterStatus(str, enum.Enum):
    """Cluster status"""
    CREATED = "created"
    DEPLOYING = "deploying"
    RUNNING = "running"
    STOPPED = "stopped"
    ERROR = "error"


# Association table for cluster-host relationship
cluster_hosts = Table(
    'cluster_hosts',
    Base.metadata,
    Column('cluster_id', Integer, ForeignKey('clusters.id'), primary_key=True),
    Column('host_id', Integer, ForeignKey('hosts.id'), primary_key=True),
    Column('role', String(50)),  # namenode, datanode, resourcemanager, etc.
)


class Host(Base):
    """Host model - represents a Linux server"""
    __tablename__ = "hosts"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    hostname = Column(String(255), nullable=False)  # IP or domain
    port = Column(Integer, default=22)
    username = Column(String(100), nullable=False, default="root")
    password = Column(EncryptedString(512), nullable=True)  # Fernet encrypted at rest
    private_key = Column(EncryptedText, nullable=True)  # Fernet encrypted at rest
    status = Column(Enum(HostStatus), default=HostStatus.UNKNOWN)
    last_check = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Agent related fields
    agent_token = Column(String(64), nullable=True, unique=True, index=True)
    agent_version = Column(String(20), nullable=True)
    is_agent_managed = Column(Integer, default=0)  # 0: manual, 1: agent managed
    
    # System information (updated by agent heartbeat)
    os_info = Column(Text, nullable=True)  # JSON: {os, kernel, arch}
    cpu_cores = Column(Integer, nullable=True)
    cpu_usage = Column(Integer, nullable=True)  # percentage 0-100
    memory_total = Column(Integer, nullable=True)  # MB
    memory_used = Column(Integer, nullable=True)  # MB
    disk_total = Column(Integer, nullable=True)  # GB
    disk_used = Column(Integer, nullable=True)  # GB
    load_avg = Column(String(50), nullable=True)  # "0.1, 0.2, 0.3"
    ip_addresses = Column(Text, nullable=True)  # JSON array of IPs
    uptime = Column(String(100), nullable=True)
    last_heartbeat = Column(DateTime, nullable=True)
    
    # Relationships
    tasks = relationship("Task", back_populates="host")


class ClusterHost(Base):
    """Cluster-Host association with role"""
    __tablename__ = "cluster_host_roles"
    
    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(Integer, ForeignKey('clusters.id'))
    host_id = Column(Integer, ForeignKey('hosts.id'))
    role = Column(String(50))  # namenode, datanode, resourcemanager, nodemanager, etc.
    
    cluster = relationship("Cluster", back_populates="host_roles")
    host = relationship("Host")


class Cluster(Base):
    """Cluster model - represents a Hadoop cluster"""
    __tablename__ = "clusters"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    plugin_type = Column(String(50), default="hadoop")  # hadoop, zookeeper, flume, etc.
    config = Column(Text, nullable=True)  # JSON config
    status = Column(Enum(ClusterStatus), default=ClusterStatus.CREATED)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    host_roles = relationship("ClusterHost", back_populates="cluster")
    tasks = relationship("Task", back_populates="cluster")


class Task(Base):
    """Task model - represents a deployment task"""
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    task_type = Column(String(50))  # install, configure, start, stop, etc.
    plugin_type = Column(String(50))  # hadoop, zookeeper, etc.
    cluster_id = Column(Integer, ForeignKey('clusters.id'), nullable=True)
    host_id = Column(Integer, ForeignKey('hosts.id'), nullable=True)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING)
    progress = Column(Integer, default=0)  # 0-100
    output = Column(Text, nullable=True)  # Task output/logs
    error = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    cluster = relationship("Cluster", back_populates="tasks")
    host = relationship("Host", back_populates="tasks")


class AgentTask(Base):
    """Agent Task model - tasks dispatched to agents"""
    __tablename__ = "agent_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    host_id = Column(Integer, ForeignKey('hosts.id'), nullable=False, index=True)
    task_type = Column(String(50), nullable=False)  # execute_script
    params = Column(Text, nullable=True)  # JSON parameters
    status = Column(Enum(AgentTaskStatus), default=AgentTaskStatus.PENDING)
    progress = Column(Integer, default=0)  # 0-100
    output = Column(Text, nullable=True)  # Execution logs
    error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    dispatched_at = Column(DateTime, nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    
    # Relationships
    host = relationship("Host")


class SoftwareVersion(Base):
    """Scraped software versions from official sites"""
    __tablename__ = "software_versions"

    id = Column(Integer, primary_key=True, index=True)
    software_type = Column(String(50), nullable=False, index=True)  # hadoop, jdk, zookeeper...
    version = Column(String(50), nullable=False)
    release_date = Column(String(50), nullable=True)
    download_url = Column(String(500), nullable=False)
    download_url_aarch64 = Column(String(500), nullable=True)
    is_latest = Column(Integer, default=0)
    scraped_at = Column(DateTime, default=datetime.utcnow)


class InstalledSoftware(Base):
    """Track installed software on hosts"""
    __tablename__ = "installed_software"
    
    id = Column(Integer, primary_key=True, index=True)
    host_id = Column(Integer, ForeignKey('hosts.id'), nullable=False, index=True)
    software_type = Column(String(50), nullable=False)  # jdk, hadoop, etc.
    name = Column(String(100), nullable=False)  # e.g., "Eclipse Temurin JDK 17"
    version = Column(String(50), nullable=False)  # e.g., "17.0.10"
    vendor = Column(String(50), nullable=True)  # e.g., "temurin", "oracle"
    install_path = Column(String(255), nullable=False)
    env_configured = Column(Integer, default=0)  # 0: no, 1: yes
    service_status = Column(String(20), nullable=True, default="")  # "running" / "stopped" / ""
    installed_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    host = relationship("Host")
