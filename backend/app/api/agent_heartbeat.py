"""
Agent 心跳处理
- 更新主机系统指标 (CPU/内存/磁盘)
- 同步已安装软件列表 (Agent 检测 -> InstalledSoftware 表)
"""
import json
import logging
from datetime import datetime

from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.models import Host, HostStatus, AgentTask, AgentTaskStatus, InstalledSoftware

logger = logging.getLogger(__name__)


async def handle_agent_heartbeat(host_id: int, data: dict, broadcast_host_fn, broadcast_fn):
    """处理 Agent 心跳: 更新 DB + 同步软件列表 + 广播给前端"""
    async with async_session_factory() as session:
        result = await session.execute(select(Host).where(Host.id == host_id))
        host = result.scalar_one_or_none()
        if not host:
            return

        host.cpu_usage = data.get("cpu_usage")
        host.memory_used = data.get("memory_used")
        host.memory_total = data.get("memory_total")
        host.disk_used = data.get("disk_used")
        host.disk_total = data.get("disk_total")
        host.load_avg = data.get("load_avg")
        host.uptime = data.get("uptime")
        host.cpu_cores = data.get("cpu_cores")
        host.status = HostStatus.ONLINE
        host.last_heartbeat = datetime.utcnow()

        ips = data.get("ip_addresses")
        if ips:
            host.ip_addresses = json.dumps(ips)

        await session.commit()

    # 软件检测同步 (独立 session, 失败不影响心跳和广播)
    detected = data.get("detected_software")
    sw_changed = False
    if detected is not None:
        try:
            async with async_session_factory() as sw_session:
                sw_changed = await _sync_from_heartbeat(sw_session, host_id, detected)
                await sw_session.commit()
        except Exception as e:
            logger.warning("Software sync error for host %d: %s", host_id, e)
        if sw_changed:
            logger.info("host=%d 软件列表已变更, Agent 检测到 %d 个: %s",
                        host_id, len(detected),
                        [s.get('type', '?') + '/' + s.get('version', '?') for s in detected])

    await broadcast_host_fn(host_id)

    if sw_changed:
        await broadcast_fn(json.dumps({
            "type": "installed_update",
            "data": {"host_id": host_id}
        }))


async def _sync_from_heartbeat(session, host_id: int, detected: list) -> bool:
    """同步 Agent 上报的软件列表到 InstalledSoftware 表

    Returns True if any records were added or deleted.
    """
    changed = False
    PKG_MANAGER_TYPES = {"mysql"}

    # 查询正在进行的卸载任务，防止心跳重建被卸载的软件记录
    active_uninstall_result = await session.execute(
        select(AgentTask).where(
            AgentTask.host_id == host_id,
            AgentTask.task_type == "execute_script",
            AgentTask.status.in_([
                AgentTaskStatus.PENDING, AgentTaskStatus.DISPATCHED,
                AgentTaskStatus.RUNNING, AgentTaskStatus.CANCELLING,
            ]),
        )
    )
    uninstalling_keys: set = set()
    for t in active_uninstall_result.scalars().all():
        try:
            p = json.loads(t.params or "{}")
            if p.get("action") == "uninstall":
                ut = p.get("software_type", "")
                uv = p.get("version", "")
                if ut:
                    uninstalling_keys.add((ut, uv))
        except Exception:
            pass

    # 构建检测集合
    detected_keys = set()
    for sw in detected:
        sw_type = sw.get("type", "")
        version = sw.get("version", "")
        if sw_type and version:
            detected_keys.add(sw_type)

    # 获取当前主机已有记录
    existing_result = await session.execute(
        select(InstalledSoftware).where(InstalledSoftware.host_id == host_id)
    )
    existing_records = existing_result.scalars().all()
    existing_map = {}
    existing_path_map = {}
    for r in existing_records:
        existing_map[(r.software_type, r.version)] = r
        if r.install_path:
            existing_path_map[(r.software_type, r.install_path)] = r

    detected_path_keys = set()
    for sw in detected:
        sw_type = sw.get("type", "")
        sw_path = sw.get("install_path", "")
        sw_ver = sw.get("version", "")
        if sw_type:
            detected_path_keys.add((sw_type, sw_path))
            detected_path_keys.add((sw_type, sw_ver))

    # 删除过期记录
    detected_type_ver = {(sw.get("type", ""), sw.get("version", "")) for sw in detected}
    for r in existing_records:
        if r.software_type in PKG_MANAGER_TYPES and r.software_type not in detected_keys:
            logger.info("删除过期记录: id=%d %s %s vendor=%s", r.id, r.software_type, r.version, r.vendor)
            await session.delete(r)
            changed = True
            continue

        still_by_ver = (r.software_type, r.version) in detected_type_ver
        still_by_path = r.install_path and (r.software_type, r.install_path) in detected_path_keys
        if not still_by_ver and not still_by_path:
            logger.info("删除过期记录: id=%d %s %s path=%s", r.id, r.software_type, r.version, r.install_path)
            await session.delete(r)
            changed = True

    # Upsert 检测到的软件
    for sw in detected:
        sw_type = sw.get("type", "")
        version = sw.get("version", "")
        name = sw.get("name", f"{sw_type} {version}")
        path = sw.get("install_path", "")
        env_var = sw.get("env_var", "")
        svc_status = sw.get("status", "")

        if not sw_type or not version:
            continue
        if (sw_type, version) in uninstalling_keys:
            continue

        if sw_type in PKG_MANAGER_TYPES:
            for r in existing_records:
                if r.software_type == sw_type and r.version != version:
                    await session.delete(r)
                    changed = True
            if (sw_type, version) in existing_map:
                existing_map[(sw_type, version)].service_status = svc_status
                continue
        else:
            if (sw_type, version) in existing_map:
                existing_map[(sw_type, version)].service_status = svc_status
                continue
            if path and (sw_type, path) in existing_path_map:
                existing_path_map[(sw_type, path)].service_status = svc_status
                continue

        record = InstalledSoftware(
            host_id=host_id,
            software_type=sw_type,
            name=name,
            version=version,
            vendor="detected",
            install_path=path,
            env_configured=1 if env_var else 0,
            service_status=svc_status,
        )
        session.add(record)
        changed = True

    return changed
