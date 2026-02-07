"""
Host Pydantic Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class HostCreate(BaseModel):
    """Schema for creating a host"""
    name: str = Field(..., min_length=1, max_length=100, description="主机名称")
    hostname: str = Field(..., min_length=1, max_length=255, description="IP地址或域名")
    port: int = Field(default=22, ge=1, le=65535, description="SSH端口")
    username: str = Field(..., min_length=1, max_length=100, description="SSH用户名")
    password: Optional[str] = Field(None, description="SSH密码")
    private_key: Optional[str] = Field(None, description="SSH私钥")


class HostUpdate(BaseModel):
    """Schema for updating a host"""
    name: Optional[str] = None
    hostname: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    private_key: Optional[str] = None


class HostResponse(BaseModel):
    """Schema for host response"""
    id: int
    name: str
    hostname: str
    port: int
    username: str
    status: str
    last_check: Optional[datetime]
    created_at: datetime

    # Agent related fields
    is_agent_managed: int = 0
    agent_version: Optional[str] = None

    # System resources (from agent heartbeat)
    os_info: Optional[str] = None
    cpu_cores: Optional[int] = None
    cpu_usage: Optional[int] = None
    memory_total: Optional[int] = None
    memory_used: Optional[int] = None
    disk_total: Optional[int] = None
    disk_used: Optional[int] = None
    load_avg: Optional[str] = None
    ip_addresses: Optional[str] = None
    uptime: Optional[str] = None
    last_heartbeat: Optional[datetime] = None

    class Config:
        from_attributes = True


class SSHTestRequest(BaseModel):
    """Schema for testing SSH connection"""
    hostname: str
    port: int = 22
    username: str
    password: Optional[str] = None
    private_key: Optional[str] = None


class SSHTestResponse(BaseModel):
    """Schema for SSH test response"""
    success: bool
    message: str
    system_info: Optional[dict] = None
