"""
Agent Pydantic Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class AgentRegisterRequest(BaseModel):
    """Schema for agent registration"""
    hostname: str = Field(..., description="系统主机名")
    ip_addresses: List[str] = Field(..., description="IP 地址列表")
    os_info: Dict[str, str] = Field(..., description="操作系统信息")
    cpu_cores: int = Field(..., description="CPU 核数")
    memory_total: int = Field(..., description="总内存 (MB)")
    disk_total: int = Field(..., description="总磁盘 (GB)")
    agent_version: str = Field(default="1.0.0", description="Agent 版本")


class AgentRegisterResponse(BaseModel):
    """Schema for agent registration response"""
    success: bool
    message: str
    host_id: Optional[int] = None
    agent_token: Optional[str] = None


class AgentHeartbeatRequest(BaseModel):
    """Schema for agent heartbeat"""
    agent_token: str = Field(..., description="Agent Token")
    cpu_usage: int = Field(..., ge=0, le=100, description="CPU 使用率")
    memory_used: int = Field(..., description="已用内存 (MB)")
    disk_used: int = Field(..., description="已用磁盘 (GB)")
    load_avg: str = Field(..., description="系统负载")
    uptime: str = Field(..., description="运行时间")
    ip_addresses: Optional[List[str]] = Field(None, description="IP 地址列表")


class AgentPendingTask(BaseModel):
    """Schema for pending task in heartbeat response"""
    task_id: int
    task_type: str
    params: Dict[str, Any]


class AgentHeartbeatResponse(BaseModel):
    """Schema for agent heartbeat response"""
    success: bool
    message: str
    pending_tasks: List[AgentPendingTask] = []


class AgentTaskCreate(BaseModel):
    """Schema for creating an agent task"""
    host_id: int = Field(..., description="目标主机 ID")
    task_type: str = Field(..., description="任务类型")
    params: Dict[str, Any] = Field(default={}, description="任务参数")


class AgentTaskResponse(BaseModel):
    """Schema for agent task response"""
    id: int
    host_id: int
    task_type: str
    params: Optional[str]  # JSON string
    status: str
    progress: int
    output: Optional[str]
    error: Optional[str]
    created_at: datetime
    dispatched_at: Optional[datetime]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]

    class Config:
        from_attributes = True


class AgentTaskStatusUpdate(BaseModel):
    """Schema for agent to update task status"""
    agent_token: str = Field(..., description="Agent Token")
    status: str = Field(..., description="任务状态: running, success, failed")
    progress: int = Field(default=0, ge=0, le=100, description="进度百分比")
    output: Optional[str] = Field(None, description="执行输出日志")
    error: Optional[str] = Field(None, description="错误信息")
