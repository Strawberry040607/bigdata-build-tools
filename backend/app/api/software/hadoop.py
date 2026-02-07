"""
Hadoop Management — version listing & cluster deployment.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import SoftwareVersionResponse, HadoopDeployRequest

router = APIRouter()


@router.get("/hadoop/versions", response_model=List[SoftwareVersionResponse])
async def list_hadoop_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get Hadoop versions from local DB. Call /versions/sync first if empty."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "hadoop")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_hadoop_versions
        await sync_hadoop_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "hadoop")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/hadoop/deploy")
async def deploy_hadoop(
    request: HadoopDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create Hadoop deployment tasks based on host_roles assignment."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.hadoop_config import (
        generate_core_site, generate_hdfs_site,
        generate_yarn_site, generate_mapred_site,
        generate_workers, generate_hadoop_env,
    )
    from app.services.scripts import generate_hadoop_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "hadoop",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(status_code=400, detail=f"未找到 Hadoop 版本: {request.version}，请先同步版本")

    # Validate hosts
    all_host_ids = [hr.host_id for hr in request.host_roles]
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

    # Find key hosts
    namenode_host = snn_host = rm_host = None
    datanode_hostnames: list[str] = []

    for hr in request.host_roles:
        hostname = host_map[hr.host_id].hostname
        if "namenode" in hr.roles:
            namenode_host = hostname
        if "secondarynamenode" in hr.roles:
            snn_host = hostname
        if "resourcemanager" in hr.roles:
            rm_host = hostname
        if "datanode" in hr.roles:
            datanode_hostnames.append(hostname)

    if not namenode_host:
        raise HTTPException(status_code=400, detail="必须指定至少一个 NameNode")

    # Generate configs
    configs = {
        "core_site_xml": generate_core_site(namenode_host, request.config_overrides),
        "hdfs_site_xml": generate_hdfs_site(
            namenode_host, request.replication, request.namenode_port,
            snn_host, request.config_overrides,
        ),
        "yarn_site_xml": generate_yarn_site(rm_host or namenode_host, request.config_overrides),
        "mapred_site_xml": generate_mapred_site(request.config_overrides),
        "workers": generate_workers(datanode_hostnames),
        "hadoop_env_sh": generate_hadoop_env(hadoop_home=request.install_path),
    }

    # Create tasks
    created_tasks = []
    for hr in request.host_roles:
        host = host_map[hr.host_id]
        is_nn = "namenode" in hr.roles

        script = generate_hadoop_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
            roles=hr.roles,
            configs=configs,
            namenode_host=namenode_host,
            is_namenode=is_nn,
        )

        params = {
            "script": script,
            "software_type": "hadoop",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
            "roles": hr.roles,
        }

        task = AgentTask(
            host_id=hr.host_id,
            task_type="execute_script",
            params=json.dumps(params),
            status=AgentTaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(task)
        await session.flush()

        pushed = await push_task_to_agent(hr.host_id, task)
        if pushed:
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()

        created_tasks.append({
            "host_id": hr.host_id,
            "host_name": host.name,
            "roles": hr.roles,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 Hadoop 部署任务",
        "tasks": created_tasks,
    }
