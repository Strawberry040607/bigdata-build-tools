"""
Cluster Pydantic Schemas
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ClusterHostRole(BaseModel):
    """Schema for host role in cluster"""
    host_id: int
    role: str  # namenode, datanode, resourcemanager, nodemanager


class ClusterCreate(BaseModel):
    """Schema for creating a cluster"""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    plugin_type: str = Field(default="hadoop")
    config: Optional[Dict[str, Any]] = None
    hosts: List[ClusterHostRole] = []


class ClusterUpdate(BaseModel):
    """Schema for updating a cluster"""
    name: Optional[str] = None
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    hosts: Optional[List[ClusterHostRole]] = None


class ClusterResponse(BaseModel):
    """Schema for cluster response"""
    id: int
    name: str
    description: Optional[str]
    plugin_type: str
    status: str
    config: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
