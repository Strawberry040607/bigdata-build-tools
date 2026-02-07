"""
WebSocket Hub — 连接管理 + 消息路由
- Frontend clients: 接收实时主机/任务更新 (JWT 认证)
- Agent clients: 双向通信 (心跳/任务下发/取消/终端)

业务逻辑已拆分到:
- agent_heartbeat.py: 心跳处理 + 软件同步
- agent_tasks.py: 任务状态处理 + 安装记录
- agent_logs.py: 日志缓冲 + 批量写入
"""
import logging
import json
import asyncio
from datetime import datetime
from typing import Dict, Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.models import Host, AgentTask, AgentTaskStatus
from app.services.auth_service import decode_access_token
from app.api.agent_heartbeat import handle_agent_heartbeat
from app.api.agent_tasks import handle_agent_task_status
from app.api.agent_logs import (
    handle_agent_task_log, flush_all_logs, cancel_flush_task,
    set_shutting_down, pop_buffered_lines,
)

logger = logging.getLogger(__name__)

router = APIRouter()

# ==================== Connection Stores ====================

frontend_connections: Set[WebSocket] = set()
agent_connections: Dict[int, WebSocket] = {}


# ==================== Shutdown Cleanup ====================

async def shutdown_cleanup():
    """优雅关闭: 取消后台任务, 刷写日志, 关闭 WebSocket 连接"""
    set_shutting_down(True)
    await cancel_flush_task()

    try:
        await flush_all_logs()
    except Exception as e:
        logger.error("Shutdown log flush error: %s", e)

    for host_id, ws in list(agent_connections.items()):
        try:
            await ws.close(code=1012, reason="Server restarting")
        except Exception:
            pass
    agent_connections.clear()

    for ws in list(frontend_connections):
        try:
            await ws.close(code=1012, reason="Server restarting")
        except Exception:
            pass
    frontend_connections.clear()

    logger.info("WebSocket connections and background tasks cleaned up")


# ==================== Push to Agent ====================

async def push_task_to_agent(host_id: int, task: AgentTask):
    """推送任务给 Agent"""
    ws = agent_connections.get(host_id)
    if not ws:
        return False

    params = {}
    if task.params:
        try:
            params = json.loads(task.params)
        except Exception:
            params = {}

    msg = json.dumps({
        "type": "new_task",
        "data": {"task_id": task.id, "task_type": task.task_type, "params": params}
    })
    try:
        await ws.send_text(msg)
        return True
    except Exception:
        agent_connections.pop(host_id, None)
        return False


async def push_cancel_to_agent(host_id: int, task_id: int):
    """推送取消指令给 Agent"""
    ws = agent_connections.get(host_id)
    if not ws:
        return False
    try:
        await ws.send_text(json.dumps({"type": "cancel_task", "data": {"task_id": task_id}}))
        return True
    except Exception:
        agent_connections.pop(host_id, None)
        return False


def is_agent_online(host_id: int) -> bool:
    return host_id in agent_connections


# ==================== Broadcast to Frontends ====================

async def _broadcast_to_frontends(message: str):
    """广播消息给所有前端 WebSocket"""
    if not frontend_connections:
        return
    dead = set()
    for conn in frontend_connections:
        try:
            await conn.send_text(message)
        except Exception:
            dead.add(conn)
    for c in dead:
        frontend_connections.discard(c)


async def broadcast_host_update(host_id: int):
    """广播主机指标更新"""
    async with async_session_factory() as session:
        result = await session.execute(select(Host).where(Host.id == host_id))
        host = result.scalar_one_or_none()
        if not host:
            return
        await _broadcast_to_frontends(json.dumps({
            "type": "host_update",
            "data": {
                "id": host.id, "name": host.name, "hostname": host.hostname,
                "status": host.status.value,
                "cpu_usage": host.cpu_usage, "cpu_cores": host.cpu_cores,
                "memory_used": host.memory_used, "memory_total": host.memory_total,
                "disk_used": host.disk_used, "disk_total": host.disk_total,
                "load_avg": host.load_avg, "uptime": host.uptime,
                "os_info": host.os_info, "ip_addresses": host.ip_addresses,
                "last_heartbeat": host.last_heartbeat.isoformat() if host.last_heartbeat else None
            }
        }))


async def broadcast_host_registered(host_id: int):
    """广播新主机注册"""
    async with async_session_factory() as session:
        result = await session.execute(select(Host).where(Host.id == host_id))
        host = result.scalar_one_or_none()
        if not host:
            return
        await _broadcast_to_frontends(json.dumps({
            "type": "host_registered",
            "data": {
                "id": host.id, "name": host.name, "hostname": host.hostname,
                "status": host.status.value, "is_agent_managed": host.is_agent_managed,
                "os_info": host.os_info, "cpu_cores": host.cpu_cores,
                "memory_total": host.memory_total, "disk_total": host.disk_total,
                "ip_addresses": host.ip_addresses,
                "last_heartbeat": host.last_heartbeat.isoformat() if host.last_heartbeat else None
            }
        }))


async def broadcast_task_update(task_id: int):
    """广播任务状态更新 (完整数据)"""
    async with async_session_factory() as session:
        result = await session.execute(select(AgentTask).where(AgentTask.id == task_id))
        task = result.scalar_one_or_none()
        if not task:
            return
        await _broadcast_to_frontends(json.dumps({
            "type": "task_update",
            "data": {
                "id": task.id, "host_id": task.host_id, "task_type": task.task_type,
                "status": task.status.value, "progress": task.progress,
                "output": task.output, "error": task.error,
                "started_at": task.started_at.isoformat() if task.started_at else None,
                "finished_at": task.finished_at.isoformat() if task.finished_at else None
            }
        }))


# ==================== WebSocket Endpoints ====================

@router.websocket("/ws")
async def frontend_ws_endpoint(websocket: WebSocket, token: str = ""):
    """前端浏览器 WebSocket (JWT 认证)"""
    if not token:
        await websocket.close(code=4001, reason="未提供认证 token")
        return
    payload = decode_access_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="token 无效或已过期")
        return

    await websocket.accept()
    frontend_connections.add(websocket)

    try:
        await websocket.send_text(json.dumps({"type": "connected", "message": "已连接"}))
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                if data == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except asyncio.TimeoutError:
                try:
                    await websocket.send_text(json.dumps({"type": "ping"}))
                except Exception:
                    break
    except WebSocketDisconnect:
        pass
    finally:
        frontend_connections.discard(websocket)


@router.websocket("/ws/agent")
async def agent_ws_endpoint(websocket: WebSocket, token: str = ""):
    """Agent WebSocket (Agent Token 认证)"""
    host_id = await _authenticate_agent(token)
    if host_id is None:
        await websocket.close(code=4001, reason="无效的 Agent Token")
        return

    await websocket.accept()

    old_ws = agent_connections.pop(host_id, None)
    if old_ws:
        try:
            await old_ws.close()
        except Exception:
            pass
    agent_connections[host_id] = websocket

    try:
        await websocket.send_text(json.dumps({"type": "connected", "message": "Agent WebSocket 已连接"}))
        await _send_pending_tasks(websocket, host_id)

        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            msg_type = msg.get("type", "")
            data = msg.get("data", {})

            if msg_type == "heartbeat":
                await handle_agent_heartbeat(host_id, data, broadcast_host_update, _broadcast_to_frontends)
            elif msg_type == "task_status":
                await handle_agent_task_status(host_id, data, broadcast_task_update, _broadcast_to_frontends, pop_buffered_lines)
            elif msg_type == "task_log":
                await handle_agent_task_log(host_id, data, _broadcast_to_frontends)
            elif msg_type == "terminal_output":
                from app.api.terminal import handle_terminal_output
                await handle_terminal_output(host_id, data)
            elif msg_type == "terminal_closed":
                from app.api.terminal import handle_terminal_closed
                await handle_terminal_closed(host_id, data)
            elif msg_type == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error("AgentWS error for host %d: %s", host_id, e)
    finally:
        if agent_connections.get(host_id) is websocket:
            agent_connections.pop(host_id, None)
        async with async_session_factory() as session:
            result = await session.execute(select(Host).where(Host.id == host_id))
            host = result.scalar_one_or_none()
            if host:
                host.last_heartbeat = datetime.utcnow()
                await session.commit()


# ==================== Internal Helpers ====================

async def _authenticate_agent(token: str) -> int:
    if not token:
        return None
    async with async_session_factory() as session:
        result = await session.execute(select(Host).where(Host.agent_token == token))
        host = result.scalar_one_or_none()
        return host.id if host else None


async def _send_pending_tasks(websocket: WebSocket, host_id: int):
    async with async_session_factory() as session:
        result = await session.execute(
            select(AgentTask).where(
                AgentTask.host_id == host_id,
                AgentTask.status.in_([AgentTaskStatus.PENDING, AgentTaskStatus.DISPATCHED])
            ).order_by(AgentTask.created_at)
        )
        tasks = result.scalars().all()
        for task in tasks:
            params = {}
            if task.params:
                try:
                    params = json.loads(task.params)
                except Exception:
                    params = {}
            await websocket.send_text(json.dumps({
                "type": "new_task",
                "data": {"task_id": task.id, "task_type": task.task_type, "params": params}
            }))
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()
        await session.commit()
