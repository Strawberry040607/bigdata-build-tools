"""
Pydantic Schemas - Re-export all schemas for backward compatibility
"""
from app.schemas.auth import (
    LoginRequest, SetupRequest, UserResponse,
    TokenResponse, AuthStatusResponse
)
from app.schemas.host import (
    HostCreate, HostUpdate, HostResponse,
    SSHTestRequest, SSHTestResponse
)
from app.schemas.cluster import (
    ClusterHostRole, ClusterCreate, ClusterUpdate, ClusterResponse
)
from app.schemas.task import (
    TaskCreate, TaskResponse, DeployRequest
)
# plugin.py 已删除 (旧插件架构废弃，已改为脚本化执行)
from app.schemas.agent import (
    AgentRegisterRequest, AgentRegisterResponse,
    AgentHeartbeatRequest, AgentHeartbeatResponse,
    AgentPendingTask, AgentTaskCreate, AgentTaskResponse,
    AgentTaskStatusUpdate
)
from app.schemas.software import (
    JDKVersion, JDKInstallRequest, InstalledSoftwareResponse,
    SoftwareVersionResponse, HadoopDeployRequest, HostRoleAssignment,
    ZookeeperDeployRequest, ZookeeperNodeAssignment,
    SparkDeployRequest, SparkNodeAssignment,
    FlinkDeployRequest, FlinkNodeAssignment,
    FlumeDeployRequest,
    KafkaDeployRequest, KafkaNodeAssignment,
    HBaseDeployRequest, HBaseNodeAssignment,
    AnacondaDeployRequest,
    EnvInitRequest, HostInitMapping,
    MySQLDeployRequest, RedisDeployRequest, BatchInstallRequest
)

__all__ = [
    # Auth
    "LoginRequest", "SetupRequest", "UserResponse",
    "TokenResponse", "AuthStatusResponse",
    # Host
    "HostCreate", "HostUpdate", "HostResponse",
    "SSHTestRequest", "SSHTestResponse",
    # Cluster
    "ClusterHostRole", "ClusterCreate", "ClusterUpdate", "ClusterResponse",
    # Task
    "TaskCreate", "TaskResponse", "DeployRequest",
    # Agent
    "AgentRegisterRequest", "AgentRegisterResponse",
    "AgentHeartbeatRequest", "AgentHeartbeatResponse",
    "AgentPendingTask", "AgentTaskCreate", "AgentTaskResponse",
    "AgentTaskStatusUpdate",
    # Software
    "JDKVersion", "JDKInstallRequest", "InstalledSoftwareResponse",
    "SoftwareVersionResponse", "HadoopDeployRequest", "HostRoleAssignment",
    "ZookeeperDeployRequest", "ZookeeperNodeAssignment",
    "SparkDeployRequest", "SparkNodeAssignment",
    "FlinkDeployRequest", "FlinkNodeAssignment",
    "FlumeDeployRequest",
    "KafkaDeployRequest", "KafkaNodeAssignment",
    "HBaseDeployRequest", "HBaseNodeAssignment",
    "EnvInitRequest", "HostInitMapping",
    "AnacondaDeployRequest",
    "MySQLDeployRequest", "RedisDeployRequest", "BatchInstallRequest",
]
