"""
HBase Management — version listing & cluster deployment.
HBase 分布式列式数据库，角色: Master / RegionServer，依赖 JDK + Hadoop + Zookeeper。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import SoftwareVersionResponse, HBaseDeployRequest

router = APIRouter()


@router.get("/hbase/versions", response_model=List[SoftwareVersionResponse])
async def list_hbase_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get HBase versions from local DB."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "hbase")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_hbase_versions
        await sync_hbase_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "hbase")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/hbase/deploy")
async def deploy_hbase(
    request: HBaseDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create HBase deployment tasks — Master + RegionServer."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_hbase_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "hbase",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(status_code=400, detail=f"未找到 HBase 版本: {request.version}，请先同步版本")

    # Validate hosts
    all_host_ids = [n.host_id for n in request.nodes]
    result = await session.execute(
        select(Host).where(Host.id.in_(all_host_ids), Host.is_agent_managed == 1)
    )
    host_map = {h.id: h for h in result.scalars().all()}

    missing = set(all_host_ids) - set(host_map.keys())
    if missing:
        raise HTTPException(status_code=400, detail=f"主机不存在或未被 Agent 管理: {missing}")

    # Check JDK
    jdk_result = await session.execute(
        select(InstalledSoftware.host_id).where(
            InstalledSoftware.host_id.in_(all_host_ids),
            InstalledSoftware.software_type == "jdk",
        )
    )
    no_jdk = set(all_host_ids) - {row[0] for row in jdk_result.all()}
    if no_jdk:
        names = [host_map[hid].name for hid in no_jdk if hid in host_map]
        raise HTTPException(status_code=400, detail=f"请先安装 JDK: {', '.join(names)}")

    # Resolve master and regionserver hosts
    master_host = ""
    regionserver_hosts: list[str] = []
    for n in request.nodes:
        if n.role in ("master", "all"):
            master_host = host_map[n.host_id].hostname
        if n.role in ("regionserver", "all"):
            regionserver_hosts.append(host_map[n.host_id].hostname)
    if not master_host:
        raise HTTPException(status_code=400, detail="必须指定一个 Master 节点")

    # Create tasks
    created_tasks = []
    for n in request.nodes:
        host = host_map[n.host_id]

        script = generate_hbase_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
            role=n.role,
            master_host=master_host,
            regionserver_hosts=regionserver_hosts,
            zookeeper_connect=request.zookeeper_connect,
            use_external_zk=request.use_external_zk,
        )

        params = {
            "script": script,
            "software_type": "hbase",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
            "role": n.role,
        }

        task = AgentTask(
            host_id=n.host_id,
            task_type="execute_script",
            params=json.dumps(params),
            status=AgentTaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(task)
        await session.flush()

        pushed = await push_task_to_agent(n.host_id, task)
        if pushed:
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()

        created_tasks.append({
            "host_id": n.host_id,
            "host_name": host.name,
            "role": n.role,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 HBase 部署任务",
        "tasks": created_tasks,
    }
