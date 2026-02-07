"""
Kafka Management — version listing & cluster deployment.
Kafka Broker 集群，每个节点分配一个唯一的 broker.id，依赖 Zookeeper。
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import SoftwareVersionResponse, KafkaDeployRequest

router = APIRouter()


@router.get("/kafka/versions", response_model=List[SoftwareVersionResponse])
async def list_kafka_versions(
    session: AsyncSession = Depends(get_session),
):
    """Get Kafka versions from local DB."""
    result = await session.execute(
        select(SoftwareVersion)
        .where(SoftwareVersion.software_type == "kafka")
        .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
    )
    versions = result.scalars().all()

    if not versions:
        from app.services.version_scraper import sync_kafka_versions
        await sync_kafka_versions(session)
        result = await session.execute(
            select(SoftwareVersion)
            .where(SoftwareVersion.software_type == "kafka")
            .order_by(SoftwareVersion.is_latest.desc(), SoftwareVersion.version.desc())
        )
        versions = result.scalars().all()

    return versions


@router.post("/kafka/deploy")
async def deploy_kafka(
    request: KafkaDeployRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create Kafka deployment tasks — one Broker per node."""
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_kafka_install_script
    from app.services.mirror import rewrite_mirror_url

    # Get download URL
    ver_result = await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "kafka",
            SoftwareVersion.version == request.version,
        )
    )
    version_info = ver_result.scalar_one_or_none()
    if not version_info:
        raise HTTPException(status_code=400, detail=f"未找到 Kafka 版本: {request.version}，请先同步版本")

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

    # Check broker.id uniqueness
    broker_ids = [n.broker_id for n in request.nodes]
    if len(set(broker_ids)) != len(broker_ids):
        raise HTTPException(status_code=400, detail="Broker ID 必须唯一，存在重复")

    # Create tasks
    created_tasks = []
    for n in request.nodes:
        host = host_map[n.host_id]

        script = generate_kafka_install_script(
            version=request.version,
            download_url=rewrite_mirror_url(version_info.download_url),
            install_path=request.install_path,
            set_env=request.set_env,
            broker_id=n.broker_id,
            zookeeper_connect=request.zookeeper_connect,
            listeners_host=host.hostname,
            log_dirs=request.log_dirs,
            num_partitions=request.num_partitions,
        )

        params = {
            "script": script,
            "software_type": "kafka",
            "version": request.version,
            "install_path": request.install_path,
            "set_env": request.set_env,
            "broker_id": n.broker_id,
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
            "broker_id": n.broker_id,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 Kafka Broker 部署任务",
        "tasks": created_tasks,
    }
