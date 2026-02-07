"""
Flume Management — version listing & deployment.
Flume 没有 Master/Slave 概念，每个节点独立运行一个 Agent。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import SoftwareVersionResponse, FlumeDeployRequest

router = APIRouter()


@router.get("/flume/versions", response_model=List[SoftwareVersionResponse])
async def list_flume_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get Flume versions from local DB."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "flume")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_flume_versions
        await sync_flume_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "flume")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/flume/deploy")
async def deploy_flume(
    request: FlumeDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create Flume deployment tasks — one Agent per host."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_flume_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "flume",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(status_code=400, detail=f"未找到 Flume 版本: {request.version}，请先同步版本")

    # Validate hosts
    result = await session.execute(
        select(Host).where(Host.id.in_(request.host_ids), Host.is_agent_managed == 1)
    )
    host_map = {h.id: h for h in result.scalars().all()}

    missing = set(request.host_ids) - set(host_map.keys())
    if missing:
        raise HTTPException(status_code=400, detail=f"主机不存在或未被 Agent 管理: {missing}")

    # Check JDK
    jdk_result = await session.execute(
        select(InstalledSoftware.host_id).where(
            InstalledSoftware.host_id.in_(request.host_ids),
            InstalledSoftware.software_type == "jdk",
        )
    )
    no_jdk = set(request.host_ids) - {row[0] for row in jdk_result.all()}
    if no_jdk:
        names = [host_map[hid].name for hid in no_jdk if hid in host_map]
        raise HTTPException(status_code=400, detail=f"请先安装 JDK: {', '.join(names)}")

    # Create tasks — one per host
    created_tasks = []
    for host_id in request.host_ids:
        host = host_map[host_id]

        script = generate_flume_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
        )

        params = {
            "script": script,
            "software_type": "flume",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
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
        "message": f"已创建 {len(created_tasks)} 个 Flume 部署任务",
        "tasks": created_tasks,
    }
