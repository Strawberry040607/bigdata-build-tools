"""
服务启停脚本生成器
根据软件类型和操作(start/stop/restart)生成对应的 bash 脚本
复用 common.py 的 user_setup_function / find_java_home 等辅助函数
"""
from app.services.scripts.common import user_setup_function


def generate_service_script(
    software_type: str,
    action: str,
    install_path: str,
) -> str:
    """
    生成服务启停 bash 脚本

    Args:
        software_type: hadoop/spark/flink/zookeeper/kafka/hbase/flume/mysql/redis
        action: start/stop/restart
        install_path: 安装路径
    """
    if action not in ("start", "stop", "restart"):
        raise ValueError(f"不支持的操作: {action}")

    handler = _HANDLERS.get(software_type)
    if not handler:
        raise ValueError(f"不支持的软件类型: {software_type}")

    user_func = user_setup_function()
    commands = handler(action, install_path)
    action_cn = {"start": "启动", "stop": "停止", "restart": "重启"}[action]

    return f'''#!/bin/bash
# 服务{action_cn}脚本 - 由 Cluster Deployer 自动生成
# 软件: {software_type} | 操作: {action} | 路径: {install_path}
# 注意: 不用 set -e, 启停命令允许部分失败 (如服务已停止时再停止)
{user_func}

INSTALL_PATH="{install_path}"
ACTION="{action}"

echo "[PROGRESS:10] 开始{action_cn} {software_type}..."

{commands}

echo "[PROGRESS:100] {software_type} {action_cn}完成"
echo "[STATUS:success]"
'''


# ==================== 各软件的启停命令 ====================

def _make_env_block(install_path: str, software_type: str) -> str:
    """生成加载环境变量 + 显式 export HOME 的 bash 代码块"""
    home_var = {
        "hadoop": "HADOOP_HOME",
        "spark": "SPARK_HOME",
        "flink": "FLINK_HOME",
        "zookeeper": "ZOOKEEPER_HOME",
        "kafka": "KAFKA_HOME",
        "hbase": "HBASE_HOME",
        "flume": "FLUME_HOME",
    }.get(software_type, "")

    exports = ""
    if home_var:
        exports = f'export {home_var}="{install_path}"\n'

    return f'''
# 加载环境变量
source /etc/profile 2>/dev/null || true
for f in /etc/profile.d/*.sh; do
    [ -f "$f" ] && source "$f" 2>/dev/null || true
done
# 显式设置 HOME 变量 (确保 run_as_user 内也能用)
{exports}export JAVA_HOME="${{JAVA_HOME:-}}"
export PATH="${{JAVA_HOME:-}}"/bin:"{install_path}"/bin:"{install_path}"/sbin:$PATH
'''

def _hadoop(action: str, path: str) -> str:
    env = _make_env_block(path, "hadoop")
    if action == "stop":
        return env + f'''
echo "[PROGRESS:30] 停止 HDFS..."
run_as_user "{path}/bin/hdfs --daemon stop namenode" 2>/dev/null || true
run_as_user "{path}/bin/hdfs --daemon stop secondarynamenode" 2>/dev/null || true
run_as_user "{path}/bin/hdfs --daemon stop datanode" 2>/dev/null || true
echo "[PROGRESS:60] 停止 YARN..."
run_as_user "{path}/bin/yarn --daemon stop resourcemanager" 2>/dev/null || true
run_as_user "{path}/bin/yarn --daemon stop nodemanager" 2>/dev/null || true
echo "[PROGRESS:90] Hadoop 已停止"
'''
    elif action == "start":
        return env + f'''
echo "[PROGRESS:30] 启动 HDFS..."
run_as_user "{path}/bin/hdfs --daemon start namenode" 2>/dev/null || true
run_as_user "{path}/bin/hdfs --daemon start secondarynamenode" 2>/dev/null || true
run_as_user "{path}/bin/hdfs --daemon start datanode" 2>/dev/null || true
echo "[PROGRESS:60] 启动 YARN..."
run_as_user "{path}/bin/yarn --daemon start resourcemanager" 2>/dev/null || true
run_as_user "{path}/bin/yarn --daemon start nodemanager" 2>/dev/null || true
echo "[PROGRESS:90] Hadoop 已启动"
'''
    else:  # restart
        return env + f'''
echo "[PROGRESS:20] 停止 Hadoop..."
run_as_user "{path}/sbin/stop-all.sh" 2>/dev/null || true
sleep 2
echo "[PROGRESS:50] 启动 Hadoop..."
run_as_user "{path}/sbin/start-all.sh" 2>/dev/null || true
echo "[PROGRESS:90] Hadoop 已重启"
'''


def _spark(action: str, path: str) -> str:
    env = _make_env_block(path, "spark")
    if action == "stop":
        return env + f'''
echo "[PROGRESS:30] 停止 Spark..."
run_as_user "{path}/sbin/stop-master.sh" 2>/dev/null || true
run_as_user "{path}/sbin/stop-worker.sh" 2>/dev/null || true
run_as_user "{path}/sbin/stop-history-server.sh" 2>/dev/null || true
echo "[PROGRESS:90] Spark 已停止"
'''
    elif action == "start":
        return env + f'''
echo "[PROGRESS:30] 启动 Spark..."
run_as_user "{path}/sbin/start-master.sh" 2>/dev/null || true
sleep 2
run_as_user "{path}/sbin/start-worker.sh spark://$(hostname):7077" 2>/dev/null || true
run_as_user "{path}/sbin/start-history-server.sh" 2>/dev/null || true
echo "[PROGRESS:90] Spark 已启动"
'''
    else:
        return env + f'''
echo "[PROGRESS:20] 停止 Spark..."
run_as_user "{path}/sbin/stop-all.sh" 2>/dev/null || true
sleep 2
echo "[PROGRESS:50] 启动 Spark..."
run_as_user "{path}/sbin/start-all.sh" 2>/dev/null || true
echo "[PROGRESS:90] Spark 已重启"
'''


def _flink(action: str, path: str) -> str:
    env = _make_env_block(path, "flink")
    cmds = {
        "start": f'run_as_user "{path}/bin/start-cluster.sh"',
        "stop": f'run_as_user "{path}/bin/stop-cluster.sh"',
        "restart": f'run_as_user "{path}/bin/stop-cluster.sh" 2>/dev/null || true\nsleep 2\nrun_as_user "{path}/bin/start-cluster.sh"',
    }
    return env + f'''
echo "[PROGRESS:50] {action} Flink..."
{cmds[action]}
echo "[PROGRESS:90] Flink {action} 完成"
'''


def _zookeeper(action: str, path: str) -> str:
    env = _make_env_block(path, "zookeeper")
    return env + f'''
echo "[PROGRESS:50] {action} Zookeeper..."
run_as_user "{path}/bin/zkServer.sh {action}"
echo "[PROGRESS:90] Zookeeper {action} 完成"
'''


def _kafka(action: str, path: str) -> str:
    env = _make_env_block(path, "kafka")
    if action == "start":
        return env + f'''
echo "[PROGRESS:50] 启动 Kafka..."
run_as_user "{path}/bin/kafka-server-start.sh -daemon {path}/config/server.properties"
echo "[PROGRESS:90] Kafka 已启动"
'''
    elif action == "stop":
        return env + f'''
echo "[PROGRESS:50] 停止 Kafka..."
run_as_user "{path}/bin/kafka-server-stop.sh" 2>/dev/null || true
echo "[PROGRESS:90] Kafka 已停止"
'''
    else:
        return env + f'''
echo "[PROGRESS:30] 停止 Kafka..."
run_as_user "{path}/bin/kafka-server-stop.sh" 2>/dev/null || true
sleep 3
echo "[PROGRESS:60] 启动 Kafka..."
run_as_user "{path}/bin/kafka-server-start.sh -daemon {path}/config/server.properties"
echo "[PROGRESS:90] Kafka 已重启"
'''


def _hbase(action: str, path: str) -> str:
    env = _make_env_block(path, "hbase")
    cmds = {
        "start": f'run_as_user "{path}/bin/start-hbase.sh"',
        "stop": f'run_as_user "{path}/bin/stop-hbase.sh"',
        "restart": f'run_as_user "{path}/bin/stop-hbase.sh" 2>/dev/null || true\nsleep 2\nrun_as_user "{path}/bin/start-hbase.sh"',
    }
    return env + f'''
echo "[PROGRESS:50] {action} HBase..."
{cmds[action]}
echo "[PROGRESS:90] HBase {action} 完成"
'''


def _flume(action: str, path: str) -> str:
    if action == "stop":
        return f'''
echo "[PROGRESS:50] 停止 Flume..."
pkill -f "org.apache.flume.node.Application" 2>/dev/null || true
echo "[PROGRESS:90] Flume 已停止"
'''
    elif action == "start":
        return f'''
echo "[PROGRESS:50] 启动 Flume..."
echo "  Flume 需要指定 agent 配置文件，请手动启动:"
echo "  {path}/bin/flume-ng agent -n a1 -c {path}/conf -f <conf-file>"
echo "[PROGRESS:90] 提示已输出"
'''
    else:
        return f'''
echo "[PROGRESS:30] 停止 Flume..."
pkill -f "org.apache.flume.node.Application" 2>/dev/null || true
echo "[PROGRESS:90] Flume 已停止 (需手动重启并指定配置)"
'''


def _mysql(action: str, path: str) -> str:
    return f'''
echo "[PROGRESS:50] {action} MySQL..."
systemctl {action} mysql 2>/dev/null || systemctl {action} mysqld 2>/dev/null || true
sleep 1
if systemctl is-active --quiet mysql 2>/dev/null || systemctl is-active --quiet mysqld 2>/dev/null; then
    echo "[PROGRESS:90] MySQL 正在运行"
else
    echo "[PROGRESS:90] MySQL 未在运行"
fi
'''


def _redis(action: str, path: str) -> str:
    return f'''
echo "[PROGRESS:50] {action} Redis..."
systemctl {action} redis 2>/dev/null || systemctl {action} redis-server 2>/dev/null || true
sleep 1
if systemctl is-active --quiet redis 2>/dev/null || systemctl is-active --quiet redis-server 2>/dev/null; then
    echo "[PROGRESS:90] Redis 正在运行"
else
    echo "[PROGRESS:90] Redis 未在运行"
fi
'''


_HANDLERS = {
    "hadoop": _hadoop,
    "spark": _spark,
    "flink": _flink,
    "zookeeper": _zookeeper,
    "kafka": _kafka,
    "hbase": _hbase,
    "flume": _flume,
    "mysql": _mysql,
    "redis": _redis,
}
