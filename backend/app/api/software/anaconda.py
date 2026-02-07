"""
Anaconda Management — version listing & installation.
版本从清华镜像 archive 爬取，存储在 SoftwareVersion 表。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import AnacondaDeployRequest, SoftwareVersionResponse

router = APIRouter()


@router.get("/anaconda/versions", response_model=List[SoftwareVersionResponse])
async def list_anaconda_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get Anaconda versions from local DB. Call /versions/sync first if empty."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "anaconda")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_anaconda_versions
        await sync_anaconda_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "anaconda")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/anaconda/deploy")
async def deploy_anaconda(
    request: AnacondaDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create Anaconda installation tasks for specified hosts."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_anaconda_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL from DB
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "anaconda",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(
            status_code=400,
            detail=f"未找到 Anaconda 版本: {request.version}，请先同步版本",
        )

    # Validate hosts
    result = await session.execute(
        select(Host).where(Host.id.in_(request.host_ids), Host.is_agent_managed == 1)
    )
    hosts = result.scalars().all()

    found_ids = {h.id for h in hosts}
    missing_ids = set(request.host_ids) - found_ids
    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail=f"主机不存在或未被 Agent 管理: {missing_ids}",
        )

    # Create tasks
    created_tasks = []
    for host in hosts:
        # Check if already installed
        existing = await session.execute(
            select(InstalledSoftware).where(
                InstalledSoftware.host_id == host.id,
                InstalledSoftware.software_type == "anaconda",
                InstalledSoftware.version == request.version,
            )
        )
        if existing.scalar_one_or_none():
            continue

        script = generate_anaconda_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
            configure_mirror=request.configure_mirror,
        )

        params = {
            "script": script,
            "software_type": "anaconda",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
        }

        task = AgentTask(
            host_id=host.id,
            task_type="execute_script",
            params=json.dumps(params),
            status=AgentTaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(task)
        await session.flush()

        pushed = await push_task_to_agent(host.id, task)
        if pushed:
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()

        created_tasks.append({
            "host_id": host.id,
            "host_name": host.name,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 Anaconda 安装任务",
        "tasks": created_tasks,
    }
