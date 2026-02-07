"""
Common software endpoints — installed list, tasks, backfill, cancel, delete, version sync, uninstall.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware, SoftwareVersion
from app.schemas import AgentTaskResponse, InstalledSoftwareResponse

router = APIRouter()


@router.get("/installed", response_model=List[InstalledSoftwareResponse])
async def get_all_installed_software(
    session: AsyncSession = Depends(get_session)
):
    """Get all installed software across all hosts"""
    result = await session.execute(
        select(InstalledSoftware).order_by(InstalledSoftware.installed_at.desc())
    )
    return result.scalars().all()


@router.get("/tasks", response_model=List[AgentTaskResponse])
async def get_software_tasks(
    status: str = None,
    session: AsyncSession = Depends(get_session)
):
    """Get all software-related tasks, optionally filtered by status"""
    query = select(AgentTask).where(
        (AgentTask.task_type == "execute_script") |
        AgentTask.task_type.like("%jdk%") |
        AgentTask.task_type.like("%hadoop%") |
        AgentTask.task_type.like("%zookeeper%") |
        AgentTask.task_type.like("%software%")
    )

    if status:
        try:
            task_status = AgentTaskStatus(status)
            query = query.where(AgentTask.status == task_status)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"无效的状态: {status}")

    query = query.order_by(AgentTask.created_at.desc())
    result = await session.execute(query)
    return result.scalars().all()


@router.post("/installed/backfill")
async def backfill_installed_software(
    session: AsyncSession = Depends(get_session)
):
    """Scan successful tasks and backfill missing InstalledSoftware records"""
    from app.api.agent_ws import _record_installed_software

    result = await session.execute(
        select(AgentTask).where(AgentTask.status == AgentTaskStatus.SUCCESS)
    )
    tasks = result.scalars().all()
    count = 0
    for task in tasks:
        before = await session.execute(select(InstalledSoftware).where(
            InstalledSoftware.host_id == task.host_id,
            InstalledSoftware.software_type.in_(["jdk", "hadoop", "zookeeper", "spark", "flink", "flume", "kafka", "hbase", "mysql"])
        ))
        before_count = len(before.scalars().all())
        await _record_installed_software(session, task)
        after = await session.execute(select(InstalledSoftware).where(
            InstalledSoftware.host_id == task.host_id,
            InstalledSoftware.software_type.in_(["jdk", "hadoop", "zookeeper", "spark", "flink", "flume", "kafka", "hbase", "mysql"])
        ))
        after_count = len(after.scalars().all())
        if after_count > before_count:
            count += 1

    await session.commit()
    return {"success": True, "message": f"已补录 {count} 条安装记录"}


@router.post("/task/{task_id}/cancel")
async def cancel_task(
    task_id: int,
    session: AsyncSession = Depends(get_session)
):
    """Cancel a running or pending task"""
    from app.api.agent_ws import push_cancel_to_agent, broadcast_task_update

    result = await session.execute(
        select(AgentTask).where(AgentTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status not in (
        AgentTaskStatus.PENDING, AgentTaskStatus.DISPATCHED, AgentTaskStatus.RUNNING
    ):
        raise HTTPException(status_code=400, detail=f"任务状态为 {task.status.value}，无法取消")

    if task.status in (AgentTaskStatus.DISPATCHED, AgentTaskStatus.RUNNING):
        task.status = AgentTaskStatus.CANCELLING
        await session.commit()

        pushed = await push_cancel_to_agent(task.host_id, task.id)
        if not pushed:
            task.status = AgentTaskStatus.CANCELLED
            task.finished_at = datetime.utcnow()
            task.output = (task.output + "\n任务已取消 (Agent 离线)") if task.output else "任务已取消 (Agent 离线)"
            await session.commit()
    else:
        task.status = AgentTaskStatus.CANCELLED
        task.finished_at = datetime.utcnow()
        await session.commit()

    await broadcast_task_update(task.id)
    return {"success": True, "message": "取消指令已发送"}


@router.delete("/task/{task_id}")
async def delete_task(
    task_id: int,
    session: AsyncSession = Depends(get_session)
):
    """Delete a task record (only completed/failed/cancelled tasks)"""
    result = await session.execute(
        select(AgentTask).where(AgentTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status in (
        AgentTaskStatus.PENDING, AgentTaskStatus.DISPATCHED,
        AgentTaskStatus.RUNNING, AgentTaskStatus.CANCELLING
    ):
        raise HTTPException(status_code=400, detail="任务正在执行中，请先取消")

    await session.delete(task)
    await session.commit()
    return {"success": True, "message": "任务已删除"}


@router.delete("/tasks/clear")
async def clear_finished_tasks(
    session: AsyncSession = Depends(get_session)
):
    """Delete all completed/failed/cancelled tasks"""
    result = await session.execute(
        select(AgentTask).where(
            AgentTask.status.in_([
                AgentTaskStatus.SUCCESS,
                AgentTaskStatus.FAILED,
                AgentTaskStatus.CANCELLED
            ])
        )
    )
    tasks = result.scalars().all()
    count = len(tasks)
    for task in tasks:
        await session.delete(task)
    await session.commit()
    return {"success": True, "message": f"已清理 {count} 条任务记录"}


@router.post("/versions/sync")
async def sync_versions(
    session: AsyncSession = Depends(get_session)
):
    """Trigger scraping of software versions from official sites"""
    from app.services.version_scraper import (
        sync_hadoop_versions, sync_zookeeper_versions,
        sync_spark_versions, sync_flink_versions,
        sync_flume_versions, sync_kafka_versions,
        sync_hbase_versions, sync_anaconda_versions,
    )

    hadoop_result = await sync_hadoop_versions(session)
    zk_result = await sync_zookeeper_versions(session)
    spark_result = await sync_spark_versions(session)
    flink_result = await sync_flink_versions(session)
    flume_result = await sync_flume_versions(session)
    kafka_result = await sync_kafka_versions(session)
    hbase_result = await sync_hbase_versions(session)
    anaconda_result = await sync_anaconda_versions(session)

    counts = {
        "Hadoop": hadoop_result.get("count", 0) or 0,
        "Zookeeper": zk_result.get("count", 0) or 0,
        "Spark": spark_result.get("count", 0) or 0,
        "Flink": flink_result.get("count", 0) or 0,
        "Flume": flume_result.get("count", 0) or 0,
        "Kafka": kafka_result.get("count", 0) or 0,
        "HBase": hbase_result.get("count", 0) or 0,
        "Anaconda": anaconda_result.get("count", 0) or 0,
    }
    all_results = [hadoop_result, zk_result, spark_result, flink_result, flume_result, kafka_result, hbase_result, anaconda_result]
    total = sum(counts.values())
    detail = ", ".join(f"{k}: {v}" for k, v in counts.items())
    return {
        "success": any(r.get("success") for r in all_results),
        "message": f"已同步 {total} 个版本 ({detail})",
        "count": total,
    }


@router.post("/service-control")
async def service_control(
    request: dict,
    session: AsyncSession = Depends(get_session)
):
    """
    服务启停控制。
    请求: {"installed_id": 1, "action": "start"|"stop"|"restart"}
    """
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_service_script

    installed_id = request.get("installed_id")
    action = request.get("action")
    if not installed_id:
        raise HTTPException(status_code=400, detail="缺少 installed_id")
    if action not in ("start", "stop", "restart"):
        raise HTTPException(status_code=400, detail="action 必须是 start/stop/restart")

    result = await session.execute(
        select(InstalledSoftware).where(InstalledSoftware.id == installed_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="安装记录不存在")

    host_result = await session.execute(
        select(Host).where(Host.id == record.host_id, Host.is_agent_managed == 1)
    )
    host = host_result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=400, detail="主机不存在或未被 Agent 管理")

    try:
        script = generate_service_script(
            software_type=record.software_type,
            action=action,
            install_path=record.install_path or "",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    action_cn = {"start": "启动", "stop": "停止", "restart": "重启"}[action]
    params = {
        "script": script,
        "software_type": record.software_type,
        "version": record.version,
        "install_path": record.install_path,
        "action": action,
    }

    task = AgentTask(
        host_id=record.host_id,
        task_type="execute_script",
        params=json.dumps(params),
        status=AgentTaskStatus.PENDING,
        created_at=datetime.utcnow(),
    )
    session.add(task)
    await session.flush()

    pushed = await push_task_to_agent(record.host_id, task)
    if pushed:
        task.status = AgentTaskStatus.DISPATCHED
        task.dispatched_at = datetime.utcnow()

    await session.commit()

    return {
        "success": True,
        "message": f"已发送 {record.software_type} {action_cn}命令",
        "host_name": host.name,
        "software": f"{record.software_type} {record.version}",
        "pushed": pushed,
    }


@router.post("/uninstall")
async def uninstall_software(
    request: dict,
    session: AsyncSession = Depends(get_session)
):
    """
    卸载指定主机上的软件。
    请求: {"installed_id": 1}
    """
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_uninstall_script

    installed_id = request.get("installed_id")
    if not installed_id:
        raise HTTPException(status_code=400, detail="缺少 installed_id")

    result = await session.execute(
        select(InstalledSoftware).where(InstalledSoftware.id == installed_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="安装记录不存在")

    host_result = await session.execute(
        select(Host).where(Host.id == record.host_id, Host.is_agent_managed == 1)
    )
    host = host_result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=400, detail="主机不存在或未被 Agent 管理")

    script = generate_uninstall_script(
        software_type=record.software_type,
        install_path=record.install_path,
        version=record.version,
    )

    params = {
        "script": script,
        "software_type": record.software_type,
        "version": record.version,
        "install_path": record.install_path,
        "action": "uninstall",
    }

    task = AgentTask(
        host_id=record.host_id,
        task_type="execute_script",
        params=json.dumps(params),
        status=AgentTaskStatus.PENDING,
        created_at=datetime.utcnow(),
    )
    session.add(task)
    await session.flush()

    pushed = await push_task_to_agent(record.host_id, task)
    if pushed:
        task.status = AgentTaskStatus.DISPATCHED
        task.dispatched_at = datetime.utcnow()

    await session.delete(record)
    await session.commit()

    return {
        "success": True,
        "message": f"已创建 {record.software_type} 卸载任务",
        "host_name": host.name,
        "software": f"{record.software_type} {record.version}",
        "pushed": pushed,
    }
