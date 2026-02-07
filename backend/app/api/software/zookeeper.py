"""
Zookeeper Management — version listing & cluster deployment.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import SoftwareVersionResponse, ZookeeperDeployRequest

router = APIRouter()


@router.get("/zookeeper/versions", response_model=List[SoftwareVersionResponse])
async def list_zookeeper_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get Zookeeper versions from local DB."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "zookeeper")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_zookeeper_versions
        await sync_zookeeper_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "zookeeper")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/zookeeper/deploy")
async def deploy_zookeeper(
    request: ZookeeperDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create Zookeeper deployment tasks for specified hosts."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.zookeeper_config import generate_zoo_cfg
    from app.services.scripts import generate_zookeeper_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "zookeeper",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(status_code=400, detail=f"未找到 Zookeeper 版本: {request.version}，请先同步版本")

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
        raise HTTPException(status_code=400, detail=f"以下主机尚未安装 JDK，请先安装: {', '.join(names)}")

    # Check myid uniqueness
    myids = [n.myid for n in request.nodes]
    if len(myids) != len(set(myids)):
        raise HTTPException(status_code=400, detail="myid 不能重复")

    # Build node info
    data_dir = request.data_dir or (request.install_path + "/data")
    nodes_info = [
        {"hostname": host_map[n.host_id].hostname, "myid": n.myid}
        for n in request.nodes
    ]

    zoo_cfg = generate_zoo_cfg(
        nodes=nodes_info,
        data_dir=data_dir,
        client_port=request.client_port,
        tick_time=request.tick_time,
        init_limit=request.init_limit,
        sync_limit=request.sync_limit,
    )

    # Create tasks
    created_tasks = []
    for n in request.nodes:
        host = host_map[n.host_id]

        script = generate_zookeeper_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
            myid=n.myid,
            zoo_cfg=zoo_cfg,
            data_dir=data_dir,
            client_port=request.client_port,
            node_count=len(request.nodes),
        )

        params = {
            "script": script,
            "software_type": "zookeeper",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
            "myid": n.myid,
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
            "myid": n.myid,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 Zookeeper 部署任务",
        "tasks": created_tasks,
    }
