"""
Agent 日志缓冲与批量写入
- task_log 消息先广播给前端 (实时), 再批量写 DB (2s 间隔)
- 避免逐行 DB commit 阻塞 WebSocket 消息循环
"""
import asyncio
import logging
from collections import defaultdict
from typing import Dict, List

from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.models import AgentTask

logger = logging.getLogger(__name__)

# ==================== Log Buffer ====================

_log_buffer: Dict[int, List[str]] = defaultdict(list)
_log_flush_task: asyncio.Task | None = None
_shutting_down: bool = False


def set_shutting_down(val: bool):
    global _shutting_down
    _shutting_down = val


def pop_buffered_lines(task_id: int) -> list:
    """取出并清空指定任务的缓冲日志"""
    return _log_buffer.pop(task_id, [])


async def handle_agent_task_log(host_id: int, data: dict, broadcast_fn):
    """处理 Agent 上报的单行日志

    Fast path: 立即广播给前端 (实时)
    Slow path: 缓冲, 定期批量写 DB
    """
    global _log_flush_task
    import json

    task_id = data.get("task_id")
    line = data.get("line", "")
    if not task_id or not line:
        return

    # 1. 立即广播给前端
    await broadcast_fn(json.dumps({
        "type": "task_log",
        "data": {"task_id": task_id, "line": line}
    }))

    # 2. 缓冲
    _log_buffer[task_id].append(line)

    # 3. 确保后台刷写任务在运行
    if not _shutting_down and (_log_flush_task is None or _log_flush_task.done()):
        _log_flush_task = asyncio.create_task(_log_flush_loop())


async def _log_flush_loop():
    """定期刷写缓冲日志到 DB, 空闲 10s 后退出"""
    idle = 0
    while idle < 5:
        await asyncio.sleep(2)
        if _log_buffer:
            await flush_all_logs()
            idle = 0
        else:
            idle += 1


async def flush_all_logs():
    """将所有缓冲日志一次性写入 DB"""
    if not _log_buffer:
        return
    snapshot = dict(_log_buffer)
    _log_buffer.clear()
    try:
        async with async_session_factory() as session:
            for task_id, lines in snapshot.items():
                result = await session.execute(
                    select(AgentTask).where(AgentTask.id == task_id)
                )
                task = result.scalar_one_or_none()
                if task:
                    combined = "\n".join(lines)
                    task.output = (task.output + "\n" + combined) if task.output else combined
            await session.commit()
    except Exception as e:
        logger.error("Log flush error: %s", e)


async def cancel_flush_task():
    """取消后台刷写任务 (用于 shutdown)"""
    global _log_flush_task
    if _log_flush_task and not _log_flush_task.done():
        _log_flush_task.cancel()
        try:
            await _log_flush_task
        except asyncio.CancelledError:
            pass
        _log_flush_task = None
