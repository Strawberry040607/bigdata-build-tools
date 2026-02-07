"""
Agent API Routes
- Registration, binary download, task management
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
import os

from app.core.database import get_session
from app.models.models import AgentTask
from app.schemas import (
    AgentRegisterRequest, AgentRegisterResponse,
    AgentHeartbeatRequest, AgentHeartbeatResponse,
    AgentTaskStatusUpdate, AgentTaskResponse
)
from app.api.agent import service, scripts

router = APIRouter()


@router.post("/register", response_model=AgentRegisterResponse)
async def register_agent(
    request: AgentRegisterRequest,
    session: AsyncSession = Depends(get_session)
):
    """Agent registration endpoint"""
    return await service.register_agent(session, request)


@router.post("/heartbeat", response_model=AgentHeartbeatResponse)
async def agent_heartbeat(
    request: AgentHeartbeatRequest,
    session: AsyncSession = Depends(get_session)
):
    """HTTP heartbeat endpoint (backward compat for Bash agent)"""
    result = await service.process_heartbeat(session, request)
    if result is None:
        raise HTTPException(status_code=401, detail="无效的 Agent Token")
    return result


@router.get("/install.sh", response_class=PlainTextResponse)
async def get_install_script():
    """Return the agent installation script"""
    script = scripts.generate_install_script()
    return PlainTextResponse(content=script, media_type="text/plain")


@router.get("/download")
async def download_agent_binary(arch: str = "x86_64"):
    """Download the pre-compiled Go agent binary"""
    base_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "static")
    base_dir = os.path.abspath(base_dir)

    if arch in ("aarch64", "arm64"):
        filename = "cluster-agent-arm64"
    else:
        filename = "cluster-agent"

    filepath = os.path.join(base_dir, filename)
    if not os.path.exists(filepath):
        raise HTTPException(
            status_code=404,
            detail=f"Agent 二进制文件不存在: {filename}。请先在 agent/ 目录执行 make build-linux"
        )

    return FileResponse(
        filepath,
        media_type="application/octet-stream",
        filename=filename
    )


@router.get("/hosts/online")
async def get_online_hosts(session: AsyncSession = Depends(get_session)):
    """Get all agent-managed hosts that are online"""
    return await service.get_online_hosts(session)


@router.post("/task/{task_id}/status")
async def update_task_status(
    task_id: int,
    request: AgentTaskStatusUpdate,
    session: AsyncSession = Depends(get_session)
):
    """Agent reports task execution status (HTTP fallback)"""
    result = await service.update_task_status(session, task_id, request)
    if result is None:
        raise HTTPException(status_code=401, detail="无效的 Agent Token")
    if result == "not_found":
        raise HTTPException(status_code=404, detail="任务不存在")
    return result


@router.get("/task/{task_id}", response_model=AgentTaskResponse)
async def get_task_detail(
    task_id: int,
    session: AsyncSession = Depends(get_session)
):
    """Get single task detail by ID"""
    result = await session.execute(
        select(AgentTask).where(AgentTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.get("/tasks/{host_id}", response_model=List[AgentTaskResponse])
async def get_host_tasks(
    host_id: int,
    session: AsyncSession = Depends(get_session)
):
    """Get all tasks for a specific host"""
    result = await session.execute(
        select(AgentTask).where(AgentTask.host_id == host_id)
        .order_by(AgentTask.created_at.desc())
    )
    return result.scalars().all()
