"""
JDK Management — version listing, install, installed query.
Uninstall is handled by the common /software/uninstall endpoint.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, InstalledSoftware
from app.schemas import JDKVersion, JDKInstallRequest, InstalledSoftwareResponse

router = APIRouter()

# ---------------------------------------------------------------------------
# JDK Download Sources — Tsinghua mirrors (updated 2026-02)
# ---------------------------------------------------------------------------
JDK_VERSIONS = {
    "temurin": {
        "vendor_name": "Eclipse Temurin",
        "versions": {
            "8": {
                "full_version": "8u482",
                "is_lts": True,
                "download_url": "https://mirrors.tuna.tsinghua.edu.cn/Adoptium/8/jdk/x64/linux/OpenJDK8U-jdk_x64_linux_hotspot_8u482b08.tar.gz",
            },
            "11": {
                "full_version": "11.0.30",
                "is_lts": True,
                "download_url": "https://mirrors.tuna.tsinghua.edu.cn/Adoptium/11/jdk/x64/linux/OpenJDK11U-jdk_x64_linux_hotspot_11.0.30_7.tar.gz",
            },
            "17": {
                "full_version": "17.0.18",
                "is_lts": True,
                "download_url": "https://mirrors.tuna.tsinghua.edu.cn/Adoptium/17/jdk/x64/linux/OpenJDK17U-jdk_x64_linux_hotspot_17.0.18_8.tar.gz",
            },
            "21": {
                "full_version": "21.0.10",
                "is_lts": True,
                "download_url": "https://mirrors.tuna.tsinghua.edu.cn/Adoptium/21/jdk/x64/linux/OpenJDK21U-jdk_x64_linux_hotspot_21.0.10_7.tar.gz",
            },
        },
    },
    "oracle": {
        "vendor_name": "Oracle OpenJDK",
        "versions": {
            "17": {
                "full_version": "17.0.2",
                "is_lts": True,
                "download_url": "https://download.java.net/java/GA/jdk17.0.2/dfd4a8d0985749f896bed50d7138ee7f/8/GPL/openjdk-17.0.2_linux-x64_bin.tar.gz",
            },
            "21": {
                "full_version": "21.0.2",
                "is_lts": True,
                "download_url": "https://download.java.net/java/GA/jdk21.0.2/f2283984656d49d69e91c558476027ac/13/GPL/openjdk-21.0.2_linux-x64_bin.tar.gz",
            },
        },
    },
    "graalvm": {
        "vendor_name": "GraalVM CE",
        "versions": {
            "17": {
                "full_version": "17.0.9",
                "is_lts": True,
                "download_url": "https://github.com/graalvm/graalvm-ce-builds/releases/download/jdk-17.0.9/graalvm-community-jdk-17.0.9_linux-x64_bin.tar.gz",
            },
            "21": {
                "full_version": "21.0.2",
                "is_lts": True,
                "download_url": "https://github.com/graalvm/graalvm-ce-builds/releases/download/jdk-21.0.2/graalvm-community-jdk-21.0.2_linux-x64_bin.tar.gz",
            },
        },
    },
}


@router.get("/jdk/versions", response_model=List[JDKVersion])
async def list_jdk_versions():
    """List all available JDK versions for installation."""
    versions = []
    for vendor, vendor_data in JDK_VERSIONS.items():
        vendor_name = vendor_data["vendor_name"]
        for version, vd in vendor_data["versions"].items():
            versions.append(JDKVersion(
                vendor=vendor,
                vendor_name=vendor_name,
                version=version,
                full_version=vd["full_version"],
                download_url=vd["download_url"],
                is_lts=vd.get("is_lts", False),
            ))
    return versions


@router.post("/jdk/install")
async def install_jdk(
    request: JDKInstallRequest,
    session: AsyncSession = Depends(get_session),
):
    """Create JDK installation tasks for specified hosts."""
    if request.vendor not in JDK_VERSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的 JDK 发行版: {request.vendor}")

    vendor_data = JDK_VERSIONS[request.vendor]
    if request.version not in vendor_data["versions"]:
        raise HTTPException(status_code=400, detail=f"不支持的版本: {request.version}")

    version_info = vendor_data["versions"][request.version]

    result = await session.execute(
        select(Host).where(Host.id.in_(request.host_ids), Host.is_agent_managed == 1)
    )
    hosts = result.scalars().all()

    found_ids = {h.id for h in hosts}
    missing_ids = set(request.host_ids) - found_ids
    if missing_ids:
        raise HTTPException(status_code=400, detail=f"以下主机不存在或未被 Agent 管理: {missing_ids}")

    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import generate_jdk_install_script

    created_tasks = []
    for host in hosts:
        existing = await session.execute(
            select(InstalledSoftware).where(
                InstalledSoftware.host_id == host.id,
                InstalledSoftware.software_type == "jdk",
                InstalledSoftware.version == request.version,
                InstalledSoftware.vendor == request.vendor,
            )
        )
        if existing.scalar_one_or_none():
            continue

        script = generate_jdk_install_script(
            vendor=request.vendor,
            vendor_name=vendor_data["vendor_name"],
            version=request.version,
            full_version=version_info["full_version"],
            download_url=version_info["download_url"],
            install_path=request.install_path,
            set_env=request.set_env,
        )

        params = {
            "script": script,
            "software_type": "jdk",
            "vendor": request.vendor,
            "vendor_name": vendor_data["vendor_name"],
            "version": request.version,
            "full_version": version_info["full_version"],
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
            "task_type": "execute_script",
            "pushed": pushed,
        })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(created_tasks)} 个 JDK 安装任务",
        "tasks": created_tasks,
    }


@router.get("/jdk/installed/{host_id}", response_model=List[InstalledSoftwareResponse])
async def get_installed_jdk(
    host_id: int,
    session: AsyncSession = Depends(get_session),
):
    """Get all JDK installations on a specific host"""
    result = await session.execute(
        select(InstalledSoftware).where(
            InstalledSoftware.host_id == host_id,
            InstalledSoftware.software_type == "jdk",
        )
    )
    return result.scalars().all()


