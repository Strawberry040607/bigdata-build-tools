"""
配置文件管理 API
- GET /read: 读取远程主机上的配置文件内容并解析
- POST /write: 将配置写入远程主机
"""
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_session
from app.models.models import Host, InstalledSoftware, AgentTask, AgentTaskStatus
from app.services.config_parser import parse_config, generate_config
from app.services.config_templates import get_template, merge_with_template, TEMPLATES

router = APIRouter()
logger = logging.getLogger(__name__)

# 配置文件路径映射 (相对于 install_path)
CONFIG_FILES = {
    "hadoop": {
        "core-site.xml": "etc/hadoop/core-site.xml",
        "hdfs-site.xml": "etc/hadoop/hdfs-site.xml",
        "yarn-site.xml": "etc/hadoop/yarn-site.xml",
        "mapred-site.xml": "etc/hadoop/mapred-site.xml",
    },
    "spark": {"spark-defaults.conf": "conf/spark-defaults.conf"},
    "flink": {"flink-conf.yaml": "conf/flink-conf.yaml"},
    "zookeeper": {"zoo.cfg": "conf/zoo.cfg"},
    "kafka": {"server.properties": "config/server.properties"},
    "hbase": {"hbase-site.xml": "conf/hbase-site.xml"},
}


@router.get("/files")
async def get_config_files(software_type: str):
    """获取指定软件支持的配置文件列表"""
    files = CONFIG_FILES.get(software_type)
    if not files:
        raise HTTPException(status_code=400, detail=f"不支持的软件类型: {software_type}")
    return {"files": list(files.keys())}


@router.get("/read")
async def read_config(
    host_id: int,
    software_type: str,
    config_file: str,
    session: AsyncSession = Depends(get_session),
):
    """
    读取远程配置文件并解析为 name-value 列表
    如果远程文件不存在，返回默认模板
    """
    from app.api.agent_ws import push_task_to_agent, agent_connections

    # 验证参数
    if software_type not in CONFIG_FILES:
        raise HTTPException(status_code=400, detail=f"不支持的软件类型: {software_type}")
    if config_file not in CONFIG_FILES[software_type]:
        raise HTTPException(status_code=400, detail=f"不支持的配置文件: {config_file}")

    # 查找安装路径
    sw_result = await session.execute(
        select(InstalledSoftware).where(
            InstalledSoftware.host_id == host_id,
            InstalledSoftware.software_type == software_type,
        )
    )
    sw = sw_result.scalar_one_or_none()

    install_path = sw.install_path if sw and sw.install_path else ""

    # 没有安装记录或 Agent 不在线 -> 返回模板
    if not install_path or host_id not in agent_connections:
        template = get_template(software_type, config_file)
        return {
            "properties": template,
            "source": "template",
            "install_path": install_path,
            "message": "使用默认模板 (未检测到远程安装或 Agent 离线)",
        }

    # 构建远程文件路径
    rel_path = CONFIG_FILES[software_type][config_file]
    full_path = f"{install_path}/{rel_path}"

    # 通过 Agent 读取文件内容
    script = f'''#!/bin/bash
if [ -f "{full_path}" ]; then
    cat "{full_path}"
    echo "[STATUS:success]"
else
    echo "[FILE_NOT_FOUND]"
    echo "[STATUS:success]"
fi
'''
    task = AgentTask(
        host_id=host_id,
        task_type="execute_script",
        params=json.dumps({"script": script, "software_type": "config_read", "action": "read"}),
        status=AgentTaskStatus.PENDING,
        created_at=datetime.utcnow(),
    )
    session.add(task)
    await session.flush()

    pushed = await push_task_to_agent(host_id, task)
    if not pushed:
        await session.rollback()
        template = get_template(software_type, config_file)
        return {"properties": template, "source": "template", "install_path": install_path, "message": "Agent 离线，使用默认模板"}

    task.status = AgentTaskStatus.DISPATCHED
    task.dispatched_at = datetime.utcnow()
    await session.commit()

    # 等待任务完成 (轮询 DB, 最多 10 秒)
    import asyncio
    for _ in range(20):
        await asyncio.sleep(0.5)
        await session.expire_all()
        result = await session.execute(select(AgentTask).where(AgentTask.id == task.id))
        task = result.scalar_one_or_none()
        if task and task.status in (AgentTaskStatus.SUCCESS, AgentTaskStatus.FAILED):
            break

    if not task or task.status != AgentTaskStatus.SUCCESS:
        template = get_template(software_type, config_file)
        return {"properties": template, "source": "template", "install_path": install_path, "message": "读取超时，使用默认模板"}

    # 解析输出
    output = task.output or ""
    if "[FILE_NOT_FOUND]" in output:
        template = get_template(software_type, config_file)
        return {"properties": template, "source": "template", "install_path": install_path, "message": "远程文件不存在，使用默认模板"}

    # 去掉脚本的标记行
    clean_lines = [line for line in output.splitlines()
                   if not line.startswith("[PROGRESS:") and not line.startswith("[STATUS:") and line != "开始执行脚本..."]
    file_content = "\n".join(clean_lines)

    remote_props = parse_config(config_file, file_content)
    merged = merge_with_template(software_type, config_file, remote_props)

    return {
        "properties": merged,
        "source": "remote",
        "install_path": install_path,
        "message": f"已读取 {full_path}",
    }


@router.post("/write")
async def write_config(
    request: dict,
    session: AsyncSession = Depends(get_session),
):
    """
    将配置写入远程主机
    请求: {host_id, software_type, config_file, install_path, properties: [{name, value}]}
    """
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts.common import user_setup_function

    host_id = request.get("host_id")
    software_type = request.get("software_type")
    config_file = request.get("config_file")
    install_path = request.get("install_path", "")
    properties = request.get("properties", [])

    if not host_id or not software_type or not config_file:
        raise HTTPException(status_code=400, detail="缺少必要参数")
    if software_type not in CONFIG_FILES or config_file not in CONFIG_FILES[software_type]:
        raise HTTPException(status_code=400, detail="不支持的软件/配置文件")

    # 查主机
    host_result = await session.execute(
        select(Host).where(Host.id == host_id, Host.is_agent_managed == 1)
    )
    host = host_result.scalar_one_or_none()
    if not host:
        raise HTTPException(status_code=400, detail="主机不存在或未被 Agent 管理")

    # 如果没传 install_path, 从安装记录获取
    if not install_path:
        sw_result = await session.execute(
            select(InstalledSoftware).where(
                InstalledSoftware.host_id == host_id,
                InstalledSoftware.software_type == software_type,
            )
        )
        sw = sw_result.scalar_one_or_none()
        if sw:
            install_path = sw.install_path

    if not install_path:
        raise HTTPException(status_code=400, detail="无法确定安装路径")

    # 生成配置文件内容
    file_content = generate_config(config_file, properties)
    rel_path = CONFIG_FILES[software_type][config_file]
    full_path = f"{install_path}/{rel_path}"

    user_func = user_setup_function()

    # 生成写入脚本 (先备份再写入)
    # 注意: 用 base64 编码传输文件内容, 避免 heredoc 转义问题
    import base64
    encoded = base64.b64encode(file_content.encode("utf-8")).decode("ascii")

    script = f'''#!/bin/bash
# 配置文件写入 - 由 Cluster Deployer 自动生成
{user_func}

TARGET="{full_path}"

echo "[PROGRESS:10] 备份旧配置..."
if [ -f "$TARGET" ]; then
    cp "$TARGET" "${{TARGET}}.bak.$(date +%Y%m%d%H%M%S)"
    echo "  已备份"
else
    mkdir -p "$(dirname "$TARGET")"
    echo "  无旧文件"
fi

echo "[PROGRESS:50] 写入新配置..."
echo "{encoded}" | base64 -d > "$TARGET"

# 设置权限
own_dir "$(dirname "$TARGET")" 2>/dev/null || true

echo "[PROGRESS:100] 配置已写入: $TARGET"
echo "[STATUS:success]"
'''

    params = {
        "script": script,
        "software_type": software_type,
        "action": "config_write",
        "config_file": config_file,
    }

    task = AgentTask(
        host_id=host_id,
        task_type="execute_script",
        params=json.dumps(params),
        status=AgentTaskStatus.PENDING,
        created_at=datetime.utcnow(),
    )
    session.add(task)
    await session.flush()

    pushed = await push_task_to_agent(host_id, task)
    if pushed:
        task.status = AgentTaskStatus.DISPATCHED
        task.dispatched_at = datetime.utcnow()

    await session.commit()

    return {
        "success": True,
        "message": f"配置写入任务已发送: {config_file}",
        "host_name": host.name,
        "pushed": pushed,
    }
