"""
Host Management API
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sql_delete
from typing import List
from datetime import datetime
import json
import asyncio

from app.core.database import get_session
from app.models.models import (
    Host, HostStatus, AgentTask, AgentTaskStatus,
    InstalledSoftware, ClusterHost, Task, cluster_hosts,
)
from app.schemas import HostCreate, HostUpdate, HostResponse, SSHTestRequest, SSHTestResponse
from app.services.ssh_service import SSHService

router = APIRouter()


@router.get("", response_model=List[HostResponse])
async def list_hosts(session: AsyncSession = Depends(get_session)):
    """获取所有主机列表"""
    result = await session.execute(select(Host))
    hosts = result.scalars().all()
    return hosts


@router.post("", response_model=HostResponse)
async def create_host(host_data: HostCreate, session: AsyncSession = Depends(get_session)):
    """创建新主机"""
    host = Host(**host_data.model_dump())
    session.add(host)
    await session.commit()
    await session.refresh(host)
    return host


@router.get("/{host_id}", response_model=HostResponse)
async def get_host(host_id: int, session: AsyncSession = Depends(get_session)):
    """获取单个主机详情"""
    result = await session.execute(select(Host).where(Host.id == host_id))
    host = result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")
    return host


@router.put("/{host_id}", response_model=HostResponse)
async def update_host(host_id: int, host_data: HostUpdate, session: AsyncSession = Depends(get_session)):
    """更新主机信息"""
    result = await session.execute(select(Host).where(Host.id == host_id))
    host = result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")
    
    update_data = host_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(host, key, value)
    
    await session.commit()
    await session.refresh(host)
    return host


@router.delete("/{host_id}")
async def delete_host(host_id: int, session: AsyncSession = Depends(get_session)):
    """删除主机: 清理远程 Agent + 删除所有关联数据库记录"""
    from app.api.agent_ws import agent_connections, push_task_to_agent, _broadcast_to_frontends

    result = await session.execute(select(Host).where(Host.id == host_id))
    host = result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    agent_cleaned = False

    # ── 1. Agent 在线时推送清理脚本 (卸载 systemd 服务 + 删除文件) ──
    if host.is_agent_managed and host_id in agent_connections:
        try:
            task = AgentTask(
                host_id=host_id,
                task_type="execute_script",
                params=json.dumps({
                    "script": _agent_cleanup_script(),
                    "software_type": "agent_cleanup",
                    "action": "uninstall",
                }),
                status=AgentTaskStatus.PENDING,
                created_at=datetime.utcnow(),
            )
            session.add(task)
            await session.flush()
            pushed = await push_task_to_agent(host_id, task)
            if pushed:
                agent_cleaned = True
                await asyncio.sleep(3)  # 等 Agent 接收并开始执行清理脚本
        except Exception:
            pass

    # ── 2. 断开 Agent WebSocket ──
    ws = agent_connections.pop(host_id, None)
    if ws:
        try:
            await ws.close()
        except Exception:
            pass

    # ── 3. 清除所有关联 DB 记录 ──
    # AgentTask
    at_result = await session.execute(select(AgentTask).where(AgentTask.host_id == host_id))
    for t in at_result.scalars().all():
        await session.delete(t)

    # InstalledSoftware
    sw_result = await session.execute(
        select(InstalledSoftware).where(InstalledSoftware.host_id == host_id)
    )
    for s in sw_result.scalars().all():
        await session.delete(s)

    # ClusterHost (cluster_host_roles)
    cr_result = await session.execute(select(ClusterHost).where(ClusterHost.host_id == host_id))
    for c in cr_result.scalars().all():
        await session.delete(c)

    # Task (旧 Task 模型)
    t_result = await session.execute(select(Task).where(Task.host_id == host_id))
    for t in t_result.scalars().all():
        await session.delete(t)

    # cluster_hosts 关联表
    await session.execute(sql_delete(cluster_hosts).where(cluster_hosts.c.host_id == host_id))

    # 删除主机本体
    await session.delete(host)
    await session.commit()

    # ── 4. 通知前端 ──
    await _broadcast_to_frontends(json.dumps({
        "type": "host_deleted",
        "data": {"id": host_id},
    }))

    if agent_cleaned:
        detail = "已发送清理命令，Agent 将自动卸载"
    elif host.is_agent_managed:
        detail = "Agent 离线，远程 Agent 文件需手动清理"
    else:
        detail = "非 Agent 管理，无需清理"

    return {"message": "主机已删除，关联数据已清理", "agent_cleanup": detail}


def _agent_cleanup_script() -> str:
    """生成 Agent 自毁脚本 (nohup 模式，无 systemd)

    Agent 现在以 nohup 后台进程运行，不在 systemd cgroup 里，
    所以直接 nohup 一个独立进程延迟清理即可，不会被连带杀掉。
    """
    return r'''#!/bin/bash
# Agent 清理脚本 - 由删除主机触发

echo "[PROGRESS:10] 开始清理 Agent..."

# 清理旧版 systemd 残留 (如果有)
systemctl stop cluster-agent 2>/dev/null || true
systemctl disable cluster-agent 2>/dev/null || true
rm -f /etc/systemd/system/cluster-agent.service
systemctl daemon-reload 2>/dev/null || true

echo "[PROGRESS:30] systemd 残留已清理"

# 用独立进程延迟清理 (nohup 下杀父进程不影响子进程)
nohup bash -c 'sleep 1; pkill -9 -x cluster-agent 2>/dev/null; sleep 1; rm -rf /opt/cluster-agent; rm -f /var/log/cluster-agent.log' &>/dev/null &
disown

echo "[PROGRESS:100] Agent 清理已安排"
echo "[STATUS:success]"
'''


@router.post("/{host_id}/test", response_model=SSHTestResponse)
async def test_host_connection(host_id: int, session: AsyncSession = Depends(get_session)):
    """测试主机SSH连接"""
    result = await session.execute(select(Host).where(Host.id == host_id))
    host = result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")
    
    ssh_service = SSHService()
    test_result = await ssh_service.test_connection(
        hostname=host.hostname,
        port=host.port,
        username=host.username,
        password=host.password,
        private_key=host.private_key
    )
    
    # Update host status
    from datetime import datetime
    host.status = HostStatus.ONLINE if test_result["success"] else HostStatus.ERROR
    host.last_check = datetime.utcnow()
    await session.commit()
    
    return test_result


@router.post("/test", response_model=SSHTestResponse)
async def test_ssh_connection(request: SSHTestRequest):
    """测试SSH连接（无需保存主机）"""
    ssh_service = SSHService()
    result = await ssh_service.test_connection(
        hostname=request.hostname,
        port=request.port,
        username=request.username,
        password=request.password,
        private_key=request.private_key
    )
    return result
