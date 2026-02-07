"""
Agent 任务状态处理
- 处理 Agent 上报的任务状态 (running/success/failed/cancelled)
- 成功后自动记录已安装软件 / 卸载后清理记录
"""
import json
import logging
from datetime import datetime

from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.models import AgentTask, AgentTaskStatus, InstalledSoftware

logger = logging.getLogger(__name__)


async def handle_agent_task_status(host_id: int, data: dict, broadcast_task_fn, broadcast_fn, pop_log_fn):
    """处理 Agent 上报的任务状态"""
    task_id = data.get("task_id")
    if not task_id:
        return

    status = data.get("status", "")

    # 终态前先取出缓冲的日志
    if status in ("success", "failed", "cancelled"):
        buffered_lines = pop_log_fn(task_id)
    else:
        buffered_lines = []

    async with async_session_factory() as session:
        result = await session.execute(
            select(AgentTask).where(AgentTask.id == task_id, AgentTask.host_id == host_id)
        )
        task = result.scalar_one_or_none()
        if not task:
            return

        now = datetime.utcnow()

        if status == "running" and task.status != AgentTaskStatus.RUNNING:
            task.status = AgentTaskStatus.RUNNING
            task.started_at = now
        elif status == "success":
            task.status = AgentTaskStatus.SUCCESS
            task.finished_at = now
        elif status == "failed":
            task.status = AgentTaskStatus.FAILED
            task.finished_at = now
        elif status == "cancelled":
            task.status = AgentTaskStatus.CANCELLED
            task.finished_at = now

        task.progress = data.get("progress", task.progress)

        if buffered_lines:
            combined = "\n".join(buffered_lines)
            task.output = (task.output + "\n" + combined) if task.output else combined

        output = data.get("output")
        if output:
            task.output = (task.output + "\n" + output) if task.output else output

        error = data.get("error")
        if error:
            task.error = error

        # 成功后处理
        if status == "success":
            try:
                t_params = json.loads(task.params or "{}") if task.params else {}
            except Exception:
                t_params = {}

            if t_params.get("action") == "uninstall":
                sw_type = t_params.get("software_type", "")
                sw_version = t_params.get("version", "")
                if sw_type:
                    stale_result = await session.execute(
                        select(InstalledSoftware).where(
                            InstalledSoftware.host_id == host_id,
                            InstalledSoftware.software_type == sw_type,
                            InstalledSoftware.version == sw_version,
                        )
                    )
                    for stale in stale_result.scalars().all():
                        await session.delete(stale)
            else:
                await _record_installed_software(session, task)

            await broadcast_fn(json.dumps({
                "type": "installed_update",
                "data": {"host_id": host_id}
            }))

        await session.commit()

    # 终态广播完整数据, 中间进度广播轻量数据
    if status in ("success", "failed", "cancelled"):
        await broadcast_task_fn(task_id)
    else:
        await broadcast_fn(json.dumps({
            "type": "task_update",
            "data": {
                "id": task_id,
                "host_id": host_id,
                "status": status,
                "progress": data.get("progress", 0),
            }
        }))


async def _record_installed_software(session, task: AgentTask):
    """任务成功后自动创建 InstalledSoftware 记录"""
    try:
        params = json.loads(task.params) if task.params else {}
    except Exception:
        return

    if params.get("action") == "uninstall":
        return

    sw_type = params.get("software_type", "")
    if not sw_type:
        return

    version = params.get("version", "")
    install_path = params.get("install_path", "")
    set_env = params.get("set_env", False)

    PKG_MANAGER_TYPES = {"mysql"}

    if sw_type in PKG_MANAGER_TYPES:
        old_rows = await session.execute(
            select(InstalledSoftware).where(
                InstalledSoftware.host_id == task.host_id,
                InstalledSoftware.software_type == sw_type,
            )
        )
        for old in old_rows.scalars().all():
            await session.delete(old)
    else:
        existing = await session.execute(
            select(InstalledSoftware).where(
                InstalledSoftware.host_id == task.host_id,
                InstalledSoftware.software_type == sw_type,
                InstalledSoftware.version == version,
            )
        )
        if existing.scalar_one_or_none():
            return
        if install_path:
            path_existing = await session.execute(
                select(InstalledSoftware).where(
                    InstalledSoftware.host_id == task.host_id,
                    InstalledSoftware.software_type == sw_type,
                    InstalledSoftware.install_path == install_path,
                )
            )
            old = path_existing.scalar_one_or_none()
            if old:
                await session.delete(old)

    # 生成名称
    name_map = {
        "jdk": lambda p: f"{p.get('vendor_name', '')} JDK {version}",
        "hadoop": lambda p: f"Hadoop {version} ({', '.join(p.get('roles', []))})" if p.get('roles') else f"Hadoop {version}",
        "zookeeper": lambda p: f"Zookeeper {version} (myid={p.get('myid', '?')})",
        "spark": lambda p: f"Spark {version} ({p.get('deploy_mode', '')}/{p.get('role', '')})",
        "flink": lambda p: f"Flink {version} ({p.get('deploy_mode', '')}/{p.get('role', '')})",
        "kafka": lambda p: f"Kafka {version} (broker={p.get('broker_id', '?')})",
        "hbase": lambda p: f"HBase {version} ({p.get('role', '')})" if p.get('role') else f"HBase {version}",
        "flume": lambda p: f"Flume {version}",
        "mysql": lambda p: f"MySQL {version} (port={p.get('port', 3306)})",
        "redis": lambda p: f"Redis {version} (port={p.get('port', 6379)})",
        "anaconda": lambda p: f"Anaconda {version}",
    }
    name_fn = name_map.get(sw_type, lambda p: f"{sw_type} {version}")
    name = name_fn(params)

    vendor_map = {"jdk": params.get("vendor", ""), "mysql": "oracle", "anaconda": "anaconda", "redis": ""}
    vendor = vendor_map.get(sw_type, "apache")

    if sw_type == "jdk":
        version = params.get("full_version", version)

    sw = InstalledSoftware(
        host_id=task.host_id,
        software_type=sw_type,
        name=name,
        version=version,
        vendor=vendor,
        install_path=install_path,
        env_configured=1 if set_env else 0,
    )
    session.add(sw)
