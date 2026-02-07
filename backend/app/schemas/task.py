"""
Task Pydantic Schemas
"""
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime


class TaskCreate(BaseModel):
    """Schema for creating a task"""
    name: str
    task_type: str
    plugin_type: str = "hadoop"
    cluster_id: Optional[int] = None
    host_id: Optional[int] = None


class TaskResponse(BaseModel):
    """Schema for task response"""
    id: int
    name: str
    task_type: str
    plugin_type: str
    status: str
    progress: int
    output: Optional[str]
    error: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class DeployRequest(BaseModel):
    """Schema for deployment request"""
    cluster_id: int
    action: str  # install, configure, start, stop, etc.
    options: Optional[Dict[str, Any]] = None
