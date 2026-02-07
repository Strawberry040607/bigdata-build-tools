"""
Batch Install — install multiple components on multiple hosts in one request.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
import json

from app.core.database import get_session
from app.models.models import Host, AgentTask, AgentTaskStatus, SoftwareVersion
from app.schemas import BatchInstallRequest

router = APIRouter()


@router.post("/batch-install")
async def batch_install(
    request: BatchInstallRequest,
    session: AsyncSession = Depends(get_session),
):
    """
    批量安装多个组件，按指定顺序为每台主机创建任务。
    任务按 components 数组顺序创建，Agent 按 FIFO 执行。
    """
    from app.api.agent_ws import push_task_to_agent
    from app.services.scripts import (
        generate_jdk_install_script,
        generate_hadoop_install_script,
        generate_zookeeper_install_script,
        generate_flink_install_script,
        generate_mysql_install_script,
        generate_anaconda_install_script,
        generate_flume_install_script,
        generate_kafka_install_script,
        generate_hbase_install_script,
        generate_redis_install_script,
    )
    from app.services.zookeeper_config import generate_zoo_cfg
    from app.services.hadoop_config import (
        generate_core_site, generate_hdfs_site,
        generate_yarn_site, generate_mapred_site,
        generate_workers, generate_hadoop_env,
    )
    from app.api.software.jdk import JDK_VERSIONS

    host_ids = request.host_ids
    components = request.components

    # 验证主机
    result = await session.execute(
        select(Host).where(Host.id.in_(host_ids), Host.is_agent_managed == 1)
    )
    host_map = {h.id: h for h in result.scalars().all()}

    missing = set(host_ids) - set(host_map.keys())
    if missing:
        raise HTTPException(status_code=400, detail=f"主机不存在或未被 Agent 管理: {missing}")

    # ── 校验: 需要版本的组件必须填写版本 ──
    NEEDS_VERSION = {"hadoop", "spark", "flink", "zookeeper", "anaconda", "flume", "kafka", "hbase"}
    missing_versions = []
    for comp in components:
        if comp.type in NEEDS_VERSION:
            ver = (comp.config or {}).get("version", "")
            if not ver:
                name_map = {
                    "hadoop": "Hadoop", "spark": "Spark", "flink": "Flink",
                    "zookeeper": "Zookeeper", "anaconda": "Anaconda",
                    "flume": "Flume", "kafka": "Kafka", "hbase": "HBase",
                }
                missing_versions.append(name_map.get(comp.type, comp.type))
    if missing_versions:
        raise HTTPException(
            status_code=400,
            detail=f"以下组件未选择版本: {', '.join(missing_versions)}，请返回配置步骤选择版本",
        )

    all_tasks = []

    for comp in components:
        comp_type = comp.type
        cfg = comp.config

        for host_id in host_ids:
            host = host_map[host_id]
            script = ""
            params: dict = {"software_type": comp_type}

            if comp_type == "jdk":
                script, params = _build_jdk(cfg, params, host, generate_jdk_install_script, JDK_VERSIONS)
            elif comp_type == "hadoop":
                script, params = await _build_hadoop(
                    cfg, params, host, session,
                    generate_hadoop_install_script,
                    generate_core_site, generate_hdfs_site,
                    generate_yarn_site, generate_mapred_site,
                    generate_workers, generate_hadoop_env,
                )
            elif comp_type == "zookeeper":
                script, params = await _build_zookeeper(
                    cfg, params, host, host_ids, host_map, session,
                    generate_zookeeper_install_script, generate_zoo_cfg,
                )
            elif comp_type == "spark":
                script, params = await _build_spark(cfg, params, host, session)
            elif comp_type == "flink":
                script, params = await _build_flink(
                    cfg, params, host, session, generate_flink_install_script,
                )
            elif comp_type == "mysql":
                script, params = _build_mysql(cfg, params, generate_mysql_install_script)
            elif comp_type == "anaconda":
                script, params = await _build_anaconda(
                    cfg, params, session, generate_anaconda_install_script,
                )
            elif comp_type == "flume":
                script, params = await _build_flume(
                    cfg, params, session, generate_flume_install_script,
                )
            elif comp_type == "kafka":
                script, params = await _build_kafka(
                    cfg, params, host, host_ids, host_map, session,
                    generate_kafka_install_script,
                )
            elif comp_type == "hbase":
                script, params = await _build_hbase(
                    cfg, params, host, session, generate_hbase_install_script,
                )
            elif comp_type == "redis":
                script, params = _build_redis(cfg, params, generate_redis_install_script)

            if not script:
                continue

            params["script"] = script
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

            all_tasks.append({
                "host_id": host_id,
                "host_name": host.name,
                "component": comp_type,
                "pushed": pushed,
            })

    await session.commit()
    return {
        "success": True,
        "message": f"已创建 {len(all_tasks)} 个安装任务 ({len(components)} 个组件 × {len(host_ids)} 台主机)",
        "tasks": all_tasks,
    }


# ---------------------------------------------------------------------------
# Private helpers — one per component type
# ---------------------------------------------------------------------------

def _build_jdk(cfg, params, host, gen_fn, jdk_versions):
    vendor = cfg.get("vendor", "temurin")
    version = cfg.get("version", "8")
    if vendor not in jdk_versions:
        return "", params
    vendor_data = jdk_versions[vendor]
    if version not in vendor_data["versions"]:
        return "", params
    vi = vendor_data["versions"][version]
    install_path = cfg.get("install_path", "/opt/module/jdk")

    script = gen_fn(
        vendor=vendor, vendor_name=vendor_data["vendor_name"],
        version=version, full_version=vi["full_version"],
        download_url=vi["download_url"], install_path=install_path,
        set_env=cfg.get("set_env", True),
    )
    params.update({
        "version": version, "vendor": vendor,
        "vendor_name": vendor_data["vendor_name"],
        "full_version": vi["full_version"],
        "install_path": install_path, "set_env": True,
    })
    return script, params


async def _build_hadoop(cfg, params, host, session, gen_fn, *config_fns):
    gen_core, gen_hdfs, gen_yarn, gen_mapred, gen_workers, gen_env = config_fns
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "hadoop",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/hadoop")
    roles = cfg.get("roles", ["namenode", "datanode", "resourcemanager", "nodemanager"])
    nn_host = host.hostname

    configs = {
        "core_site_xml": gen_core(nn_host),
        "hdfs_site_xml": gen_hdfs(nn_host, replication=1),
        "yarn_site_xml": gen_yarn(nn_host),
        "mapred_site_xml": gen_mapred(),
        "workers": gen_workers([host.hostname]),
        "hadoop_env_sh": gen_env(hadoop_home=install_path),
    }
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        roles=roles, configs=configs,
        namenode_host=nn_host, is_namenode="namenode" in roles,
    )
    params.update({"version": version, "install_path": install_path, "set_env": True, "roles": roles})
    return script, params


async def _build_zookeeper(cfg, params, host, host_ids, host_map, session, gen_fn, gen_zoo):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "zookeeper",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/zookeeper")
    myid = host_ids.index(host.id) + 1
    data_dir = install_path + "/data"
    nodes_info = [
        {"hostname": host_map[hid].hostname, "myid": host_ids.index(hid) + 1}
        for hid in host_ids
    ]
    zoo_cfg = gen_zoo(nodes=nodes_info, data_dir=data_dir)

    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        myid=myid, zoo_cfg=zoo_cfg, data_dir=data_dir,
        client_port=2181, node_count=len(host_ids),
    )
    params.update({"version": version, "install_path": install_path, "set_env": True, "myid": myid})
    return script, params


async def _build_spark(cfg, params, host, session):
    from app.services.scripts import generate_spark_install_script

    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "spark",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/spark")
    deploy_mode = cfg.get("deploy_mode", "yarn")
    script = generate_spark_install_script(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        deploy_mode=deploy_mode, role="all",
        master_host=host.hostname, worker_hosts=[host.hostname],
        history_server=True,
    )
    params.update({
        "version": version, "install_path": install_path,
        "set_env": True, "deploy_mode": deploy_mode, "role": "all",
    })
    return script, params


async def _build_flink(cfg, params, host, session, gen_fn):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "flink",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/flink")
    deploy_mode = cfg.get("deploy_mode", "yarn")
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        deploy_mode=deploy_mode, role="all",
        jobmanager_host=host.hostname,
    )
    params.update({
        "version": version, "install_path": install_path,
        "set_env": True, "deploy_mode": deploy_mode, "role": "all",
    })
    return script, params


def _build_mysql(cfg, params, gen_fn):
    version = cfg.get("version", "8.0")
    script = gen_fn(
        version=version,
        root_password=cfg.get("root_password", "root"),
        port=cfg.get("port", 3306),
        charset=cfg.get("charset", "utf8mb4"),
        allow_remote=cfg.get("allow_remote", True),
    )
    params.update({
        "version": version, "install_path": "/var/lib/mysql",
        "port": cfg.get("port", 3306),
    })
    return script, params


async def _build_anaconda(cfg, params, session, gen_fn):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "anaconda",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/anaconda3")
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=cfg.get("set_env", True),
        configure_mirror=cfg.get("configure_mirror", True),
    )
    params.update({
        "version": version, "install_path": install_path, "set_env": True,
    })
    return script, params


async def _build_flume(cfg, params, session, gen_fn):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "flume",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/flume")
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=cfg.get("set_env", True),
    )
    params.update({
        "version": version, "install_path": install_path, "set_env": True,
    })
    return script, params


async def _build_kafka(cfg, params, host, host_ids, host_map, session, gen_fn):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "kafka",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/kafka")
    broker_id = host_ids.index(host.id)
    zk_connect = cfg.get("zookeeper_connect", "localhost:2181")
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        broker_id=broker_id, zookeeper_connect=zk_connect,
        listeners_host=host.hostname,
        num_partitions=cfg.get("num_partitions", 1),
    )
    params.update({
        "version": version, "install_path": install_path,
        "set_env": True, "broker_id": broker_id,
    })
    return script, params


async def _build_hbase(cfg, params, host, session, gen_fn):
    version = cfg.get("version", "")
    ver_info = (await session.execute(
        select(SoftwareVersion).where(
            SoftwareVersion.software_type == "hbase",
            SoftwareVersion.version == version,
        )
    )).scalar_one_or_none()
    if not ver_info:
        return "", params

    install_path = cfg.get("install_path", "/opt/module/hbase")
    zk_connect = cfg.get("zookeeper_connect", "localhost:2181")
    script = gen_fn(
        version=version, download_url=ver_info.download_url,
        install_path=install_path, set_env=True,
        role="all", master_host=host.hostname,
        regionserver_hosts=[host.hostname],
        zookeeper_connect=zk_connect,
        use_external_zk=cfg.get("use_external_zk", True),
    )
    params.update({
        "version": version, "install_path": install_path,
        "set_env": True, "role": "all",
    })
    return script, params


def _build_redis(cfg, params, gen_fn):
    port = cfg.get("port", 6379)
    script = gen_fn(
        port=port,
        password=cfg.get("password", ""),
        bind_address=cfg.get("bind_address", "0.0.0.0"),
        maxmemory=cfg.get("maxmemory", ""),
        maxmemory_policy=cfg.get("maxmemory_policy", "noeviction"),
        databases=cfg.get("databases", 16),
        appendonly=cfg.get("appendonly", True),
        protected_mode=cfg.get("protected_mode", False),
    )
    params.update({
        "version": "latest", "install_path": "/var/lib/redis",
        "port": port,
    })
    return script, params
