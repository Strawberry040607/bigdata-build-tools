"""
Environment Initialization — 集群基础环境配置
配置 /etc/hosts、主机名、SSH 免密、关闭防火墙/SELinux
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
import json
import subprocess
import tempfile
import os

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus
from app.schemas import EnvInitRequest

router = APIRouter()


def _generate_ssh_keypair() -> tuple[str, str]:
    """
    生成一个 SSH RSA 密钥对，供所有集群节点共享使用。
    Windows 10+ 自带 OpenSSH，Git for Windows 也带 ssh-keygen。
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        key_file = os.path.join(tmpdir, "cluster_key")
        # 尝试多个 ssh-keygen 路径
        candidates = [
            "ssh-keygen",
            r"C:\Program Files\Git\usr\bin\ssh-keygen.exe",
            r"C:\Windows\System32\OpenSSH\ssh-keygen.exe",
        ]
        for ssh_keygen in candidates:
            try:
                subprocess.run(
                    [ssh_keygen, "-t", "rsa", "-b", "2048",
                     "-N", "", "-f", key_file, "-q", "-C", "cluster-deployer"],
                    check=True, capture_output=True, timeout=15,
                )
                break
            except (subprocess.CalledProcessError, FileNotFoundError, OSError):
                continue
        else:
            raise RuntimeError(
                "ssh-keygen 不可用。请确保安装了 OpenSSH (Windows 10+ 自带) 或 Git for Windows"
            )

        with open(key_file, "r") as f:
            private_key = f.read().strip()
        with open(key_file + ".pub", "r") as f:
            public_key = f.read().strip()
        return private_key, public_key


@router.post("/env/init")
async def env_init(
    request: EnvInitRequest,
    session: AsyncSession = Depends(get_session),
):
    """
    创建集群环境初始化任务。
    每个节点一个任务，包含: hostname设置、/etc/hosts、SSH免密、防火墙、SELinux。
    """
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts.env_init import generate_env_init_script

    # Validate hosts
    all_host_ids = [h.host_id for h in request.hosts]
    result = await session.execute(
        select(Host).where(Host.id.in_(all_host_ids), Host.is_agent_managed == 1)
    )
    host_map = {h.id: h for h in result.scalars().all()}

    missing = set(all_host_ids) - set(host_map.keys())
    if missing:
        raise HTTPException(status_code=400, detail=f"主机不存在或未被 Agent 管理: {missing}")

    # Build /etc/hosts entries from all selected hosts
    hosts_entries = []
    for h in request.hosts:
        host = host_map[h.host_id]
        hosts_entries.append({
            "ip": host.hostname,  # hostname field stores IP
            "hostname": h.hostname_to_set,
        })

    # Generate SSH key pair (shared by all nodes)
    ssh_private_key = ""
    ssh_public_key = ""
    if request.configure_ssh_keys:
        try:
            ssh_private_key, ssh_public_key = _generate_ssh_keypair()
        except RuntimeError as e:
            raise HTTPException(status_code=500, detail=str(e))

    # Create tasks
    items = []
    if request.configure_hostname:
        items.append("主机名")
    if request.configure_hosts_file:
        items.append("/etc/hosts")
    if request.configure_ssh_keys:
        items.append("SSH免密")
    if request.disable_firewall:
        items.append("防火墙")
    if request.disable_selinux:
        items.append("SELinux")

    created_tasks = []
    for h in request.hosts:
        host = host_map[h.host_id]

        script = generate_env_init_script(
            hostname_to_set=h.hostname_to_set,
            hosts_entries=hosts_entries,
            configure_hosts_file=request.configure_hosts_file,
            configure_hostname=request.configure_hostname,
            configure_ssh_keys=request.configure_ssh_keys,
            disable_firewall=request.disable_firewall,
            disable_selinux=request.disable_selinux,
            ssh_private_key=ssh_private_key,
            ssh_public_key=ssh_public_key,
        )

        params = {
            "script": script,
            "software_type": "env_init",
            "version": "-",
            "install_path": "-",
            "items": items,
            "hostname_to_set": h.hostname_to_set,
        }

        task = AgentTask(
            host_id=h.host_id,
            task_type="execute_script",
            params=json.dumps(params),
            status=AgentTaskStatus.PENDING,
            created_at=datetime.utcnow(),
        )
        session.add(task)
        await session.flush()

        pushed = await push_task_to_agent(h.host_id, task)
        if pushed:
            task.status = AgentTaskStatus.DISPATCHED
            task.dispatched_at = datetime.utcnow()

        created_tasks.append({
            "host_id": h.host_id,
            "host_name": host.name,
            "hostname_to_set": h.hostname_to_set,
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个环境初始化任务 ({', '.join(items)})",
        "tasks": created_tasks,
    }
