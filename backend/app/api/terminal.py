"""
Web Terminal — 通过 Agent WebSocket 隧道转发
前端 xterm.js <-> 后端 WebSocket <-> Agent WebSocket <-> Agent 本地 PTY bash

不需要 SSH 凭据，通过已有的 Agent 连接转发终端数据。
"""
import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, WebSocket
from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.models import Host
from app.services.auth_service import decode_access_token

router = APIRouter()
logger = logging.getLogger(__name__)

# 活跃的终端 session: session_id -> {"ws": frontend_websocket, "host_id": int}
_terminal_sessions = {}


async def handle_terminal_output(host_id: int, data: dict):
    """Agent 发来的终端输出, 转发给前端 WebSocket"""
    session_id = data.get("session_id", "")
    output = data.get("data", "")
    sess = _terminal_sessions.get(session_id)
    if sess and sess["host_id"] == host_id:
        try:
            await sess["ws"].send_text(output)
        except Exception:
            pass


async def handle_terminal_closed(host_id: int, data: dict):
    """Agent 通知终端关闭"""
    session_id = data.get("session_id", "")
    sess = _terminal_sessions.pop(session_id, None)
    if sess:
        try:
            await sess["ws"].send_text("\r\n\x1b[33m终端已关闭\x1b[0m\r\n")
            await sess["ws"].close()
        except Exception:
            pass


@router.websocket("/ws")
async def terminal_ws(websocket: WebSocket, host_id: int = 0, token: str = ""):
    """WebSocket 终端端点 — 通过 Agent 隧道"""
    from app.api.agent_ws import agent_connections

    # ── 1. JWT 认证 ──
    if not token:
        await websocket.close(code=4001, reason="未提供认证 token")
        return
    payload = decode_access_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="token 无效或已过期")
        return
    if not host_id:
        await websocket.close(code=4002, reason="未指定主机")
        return

    # ── 2. 查询主机 ──
    async with async_session_factory() as session:
        result = await session.execute(select(Host).where(Host.id == host_id))
        host = result.scalar_one_or_none()

    if not host:
        await websocket.close(code=4003, reason="主机不存在")
        return

    # ── 3. 检查 Agent 在线 ──
    agent_ws = agent_connections.get(host_id)
    if not agent_ws:
        await websocket.close(code=4004, reason="Agent 不在线")
        return

    await websocket.accept()

    # ── 4. 生成 session_id, 通知 Agent 启动终端 ──
    session_id = str(uuid.uuid4())[:8]
    _terminal_sessions[session_id] = {"ws": websocket, "host_id": host_id}

    try:
        # 发送 terminal_start 给 Agent
        await agent_ws.send_text(json.dumps({
            "type": "terminal_start",
            "data": {"session_id": session_id, "cols": 120, "rows": 30},
        }))
        logger.info("终端启动 session=%s host=%d", session_id, host_id)

        # ── 5. 读前端输入 -> 转发给 Agent ──
        while True:
            data = await websocket.receive_text()

            # resize 消息
            if data.startswith('{"type":"resize"'):
                try:
                    msg = json.loads(data)
                    if msg.get("type") == "resize":
                        await agent_ws.send_text(json.dumps({
                            "type": "terminal_resize",
                            "data": {
                                "session_id": session_id,
                                "cols": msg.get("cols", 120),
                                "rows": msg.get("rows", 30),
                            },
                        }))
                        continue
                except Exception:
                    pass

            # 普通输入
            await agent_ws.send_text(json.dumps({
                "type": "terminal_input",
                "data": {"session_id": session_id, "data": data},
            }))

    except Exception:
        pass
    finally:
        # ── 6. 清理 ──
        _terminal_sessions.pop(session_id, None)
        # 通知 Agent 关闭终端
        try:
            agent_ws = agent_connections.get(host_id)
            if agent_ws:
                await agent_ws.send_text(json.dumps({
                    "type": "terminal_close",
                    "data": {"session_id": session_id},
                }))
        except Exception:
            pass
        try:
            await websocket.close()
        except Exception:
            pass
        logger.info("终端结束 session=%s host=%d", session_id, host_id)
