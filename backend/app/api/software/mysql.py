"""
MySQL Management — deployment via apt/yum package manager.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus
from app.schemas import MySQLDeployRequest

router = APIRouter()


@router.post("/mysql/deploy")
async def deploy_mysql(
    request: MySQLDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create MySQL deployment tasks for specified hosts."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_mysql_install_script

    result = await session.execute(
        select(Host).where(Host.id.in_(request.host_ids), Host.is_agent_managed == 1)
    )
    host_map = {h.id: h for h in result.scalars().all()}

    missing = set(request.host_ids) - set(host_map.keys())
    if missing:
        raise HTTPException(status_code=400, detail=f"主机不存在或未被 Agent 管理: {missing}")

    created_tasks = []
    for host_id in request.host_ids:
        host = host_map[host_id]

        script = generate_mysql_install_script(
            version=request.version,
            root_password=request.root_password,
            port=request.port,
            data_dir=request.data_dir,
            bind_address=request.bind_address,
            charset=request.charset,
            allow_remote=request.allow_remote,
        )

        params = {
            "script": script,
            "software_type": "mysql",
            "version": request.version,
            "install_path": request.data_dir,
            "set_env": False,
            "port": request.port,
        }

        task = AgentTask(
            host_id=host_id,
            task_type="execute_script",
            params=json.dumps(params),
            status=AgentTaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(task)
        await session.flush()

        pushed = await push_task_to_agent(host_id, task)
        if pushed:
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()

        created_tasks.append({
            "host_id": host_id,
            "host_name": host.name,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 MySQL 部署任务",
        "tasks": created_tasks,
    }
