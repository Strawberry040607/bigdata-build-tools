"""
Agent Business Logic
- Registration
- Heartbeat processing
- Task status updates
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timedelta
import secrets
import json

from app.models.models import Host, HostStatus, AgentTask, AgentTaskStatus
from app.schemas import (
    AgentRegisterRequest, AgentRegisterResponse,
    AgentHeartbeatRequest, AgentHeartbeatResponse,
    AgentPendingTask, AgentTaskStatusUpdate
)


# Agent script version
AGENT_VERSION = "1.0.0"


def generate_agent_token() -> str:
    """Generate a unique agent token"""
    return secrets.token_hex(32)


async def register_agent(
    session: AsyncSession,
    request: AgentRegisterRequest
) -> AgentRegisterResponse:
    """
    Register or update an agent host.
    Returns registration response with token.
    """
    # Try to find existing host by IP
    existing_host = None
    for ip in request.ip_addresses:
        result = await session.execute(
            select(Host).where(Host.hostname == ip)
        )
        existing_host = result.scalar_one_or_none()
        if existing_host:
            break

    # Also try by hostname
    if not existing_host:
        result = await session.execute(
            select(Host).where(Host.name == request.hostname)
        )
        existing_host = result.scalar_one_or_none()

    if existing_host:
        return await _update_existing_host(session, existing_host, request)
    else:
        return await _create_new_host(session, request)


async def _update_existing_host(
    session: AsyncSession,
    host: Host,
    request: AgentRegisterRequest
) -> AgentRegisterResponse:
    """Update an existing host with new agent data"""
    host.agent_token = generate_agent_token()
    host.agent_version = request.agent_version
    host.is_agent_managed = 1
    host.os_info = json.dumps(request.os_info)
    host.cpu_cores = request.cpu_cores
    host.memory_total = request.memory_total
    host.disk_total = request.disk_total
    host.ip_addresses = json.dumps(request.ip_addresses)
    host.status = HostStatus.ONLINE
    host.last_heartbeat = datetime.utcnow()

    await session.commit()

    from app.api.agent_ws import broadcast_host_registered
    await broadcast_host_registered(host.id)

    return AgentRegisterResponse(
        success=True,
        message="Agent 已更新注册",
        host_id=host.id,
        agent_token=host.agent_token
    )


async def _create_new_host(
    session: AsyncSession,
    request: AgentRegisterRequest
) -> AgentRegisterResponse:
    """Create a new host from agent registration"""
    primary_ip = request.ip_addresses[0] if request.ip_addresses else request.hostname
    agent_token = generate_agent_token()

    host = Host(
        name=request.hostname,
        hostname=primary_ip,
        port=22,
        username="root",
        status=HostStatus.ONLINE,
        agent_token=agent_token,
        agent_version=request.agent_version,
        is_agent_managed=1,
        os_info=json.dumps(request.os_info),
        cpu_cores=request.cpu_cores,
        memory_total=request.memory_total,
        disk_total=request.disk_total,
        ip_addresses=json.dumps(request.ip_addresses),
        last_heartbeat=datetime.utcnow()
    )

    session.add(host)
    await session.commit()
    await session.refresh(host)

    from app.api.agent_ws import broadcast_host_registered
    await broadcast_host_registered(host.id)

    return AgentRegisterResponse(
        success=True,
        message="Agent 注册成功",
        host_id=host.id,
        agent_token=agent_token
    )


async def process_heartbeat(
    session: AsyncSession,
    request: AgentHeartbeatRequest
) -> AgentHeartbeatResponse:
    """
    Process agent heartbeat: update metrics and return pending tasks.
    """
    # Find host by token
    result = await session.execute(
        select(Host).where(Host.agent_token == request.agent_token)
    )
    host = result.scalar_one_or_none()

    if not host:
        return None  # Will raise 401 in router

    # Update system metrics
    host.cpu_usage = request.cpu_usage
    host.memory_used = request.memory_used
    host.disk_used = request.disk_used
    host.load_avg = request.load_avg
    host.uptime = request.uptime
    host.status = HostStatus.ONLINE
    host.last_heartbeat = datetime.utcnow()

    if request.ip_addresses:
        host.ip_addresses = json.dumps(request.ip_addresses)

    # Query and dispatch pending tasks
    pending_task_list = await _dispatch_pending_tasks(session, host.id)

    await session.commit()

    from app.api.agent_ws import broadcast_host_update
    await broadcast_host_update(host.id)

    return AgentHeartbeatResponse(
        success=True,
        message="心跳已接收",
        pending_tasks=pending_task_list
    )


async def _dispatch_pending_tasks(
    session: AsyncSession,
    host_id: int
) -> list:
    """Query pending tasks for a host and mark them as dispatched"""
    task_result = await session.execute(
        select(AgentTask).where(
            AgentTask.host_id == host_id,
            AgentTask.status == AgentTaskStatus.PENDING
        ).order_by(AgentTask.created_at)
    )
    pending_tasks = task_result.scalars().all()

    pending_task_list = []
    for task in pending_tasks:
        task.status = AgentTaskStatus.DISPATCHED
        task.dispatched_at = datetime.utcnow()

        params = {}
        if task.params:
            try:
                params = json.loads(task.params)
            except Exception:
                params = {}

        pending_task_list.append(AgentPendingTask(
            task_id=task.id,
            task_type=task.task_type,
            params=params
        ))

    return pending_task_list


async def update_task_status(
    session: AsyncSession,
    task_id: int,
    request: AgentTaskStatusUpdate
) -> dict:
    """
    Update agent task status from agent report.
    Returns None if auth fails, raises on not found.
    """
    # Verify agent token
    result = await session.execute(
        select(Host).where(Host.agent_token == request.agent_token)
    )
    host = result.scalar_one_or_none()

    if not host:
        return None  # Will raise 401 in router

    # Get the task
    task_result = await session.execute(
        select(AgentTask).where(
            AgentTask.id == task_id,
            AgentTask.host_id == host.id
        )
    )
    task = task_result.scalar_one_or_none()

    if not task:
        return "not_found"  # Will raise 404 in router

    # Update task status
    now = datetime.utcnow()

    if request.status == "running" and task.status != AgentTaskStatus.RUNNING:
        task.status = AgentTaskStatus.RUNNING
        task.started_at = now
    elif request.status == "success":
        task.status = AgentTaskStatus.SUCCESS
        task.finished_at = now
    elif request.status == "failed":
        task.status = AgentTaskStatus.FAILED
        task.finished_at = now

    task.progress = request.progress

    if request.output:
        task.output = (task.output + "\n" + request.output) if task.output else request.output

    # 成功后处理: 记录已安装软件
    if request.status == "success":
        from app.api.agent_ws import _record_installed_software
        await _record_installed_software(session, task)

    if request.error:
        task.error = request.error

    await session.commit()

    from app.api.agent_ws import broadcast_task_update
    await broadcast_task_update(task.id)

    return {"success": True, "message": "任务状态已更新"}


async def get_online_hosts(session: AsyncSession) -> list:
    """Get all agent-managed hosts with updated online/offline status"""
    offline_threshold = datetime.utcnow() - timedelta(seconds=90)

    result = await session.execute(
        select(Host).where(Host.is_agent_managed == 1)
    )
    hosts = result.scalars().all()

    for host in hosts:
        if host.last_heartbeat and host.last_heartbeat < offline_threshold:
            host.status = HostStatus.OFFLINE

    await session.commit()

    return [
        {
            "id": h.id,
            "name": h.name,
            "hostname": h.hostname,
            "status": h.status.value,
            "cpu_usage": h.cpu_usage,
            "memory_used": h.memory_used,
            "memory_total": h.memory_total,
            "disk_used": h.disk_used,
            "disk_total": h.disk_total,
            "last_heartbeat": h.last_heartbeat.isoformat() if h.last_heartbeat else None
        }
        for h in hosts
    ]
