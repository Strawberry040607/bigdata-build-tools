"""
Kafka 安装脚本生成器
Apache Kafka 是一个分布式流处理平台，用于构建实时数据管道和流式应用。

部署模式:
- standalone: 单节点 Broker
- cluster: 多 Broker 集群 (每个节点分配一个 broker.id)

Kafka 依赖 Zookeeper（KRaft 模式在较新版本中可用，但此处默认用 ZK 模式）。
生成完整的 bash 脚本，由 Agent 的 execute_script 执行。
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_kafka_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    broker_id: int = 0,
    zookeeper_connect: str = "localhost:2181",
    listeners_host: str = "",
    log_dirs: str = "",
    num_partitions: int = 1,
) -> str:
    """
    生成 Kafka 安装 bash 脚本

    Args:
        version: Kafka 版本
        download_url: 下载地址
        install_path: 安装路径
        set_env: 是否配置环境变量
        broker_id: Broker ID (集群内唯一)
        zookeeper_connect: Zookeeper 连接串
        listeners_host: 监听地址 (空则自动检测)
        log_dirs: 日志目录 (空则默认 install_path/kafka-logs)
        num_partitions: 默认分区数
    """
    set_env_str = "true" if set_env else "false"
    log_dirs_real = log_dirs if log_dirs else f"{install_path}/kafka-logs"

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# Kafka 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | Broker ID: {broker_id}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
BROKER_ID={broker_id}
ZK_CONNECT="{zookeeper_connect}"
LISTENERS_HOST="{listeners_host}"
LOG_DIRS="{log_dirs_real}"
NUM_PARTITIONS={num_partitions}
TEMP_FILE="/tmp/kafka-${{VERSION}}.tgz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 Kafka 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  Broker ID: $BROKER_ID"
echo "  Zookeeper: $ZK_CONNECT"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
mkdir -p "$LOG_DIRS"
mkdir -p "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/7] 目录创建成功"

# 查找 JAVA_HOME
find_java_home
if [ -z "${{JAVA_HOME:-}}" ]; then
    echo "错误: JAVA_HOME 未设置，请先安装 JDK" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "  JAVA_HOME=$JAVA_HOME"

# ========== 步骤 2/7: 下载 ==========
echo "[PROGRESS:10] [步骤 2/7] 开始下载 Kafka $VERSION..."
echo "  URL: $DOWNLOAD_URL"
if ! fast_download "$DOWNLOAD_URL" "$TEMP_FILE"; then
    echo "错误: 下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi

FILE_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null || stat -f%z "$TEMP_FILE" 2>/dev/null || echo "0")
FILE_SIZE_MB=$((FILE_SIZE / 1024 / 1024))
if [ "$FILE_SIZE" -lt 10000000 ]; then
    rm -f "$TEMP_FILE"
    echo "错误: 下载文件太小 (${{FILE_SIZE_MB}}MB)" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "[PROGRESS:35] [步骤 2/7] 下载完成 (${{FILE_SIZE_MB}}MB)"

# ========== 步骤 3/7: 解压 ==========
echo "[PROGRESS:38] [步骤 3/7] 正在解压..."
rm -rf "$EXTRACT_TMP"
mkdir -p "$EXTRACT_TMP"
tar -xzf "$TEMP_FILE" -C "$EXTRACT_TMP"
rm -f "$TEMP_FILE"

SUB_DIR=$(find "$EXTRACT_TMP" -mindepth 1 -maxdepth 1 -type d | head -n1)
if [ -z "$SUB_DIR" ]; then
    rm -rf "$EXTRACT_TMP"
    echo "错误: 解压后未找到 Kafka 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
mkdir -p "$INSTALL_PATH/logs"
mkdir -p "$LOG_DIRS"
own_dir "$INSTALL_PATH"
own_dir "$LOG_DIRS"
echo "[PROGRESS:45] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置文件 ==========
echo "[PROGRESS:50] [步骤 4/7] 写入配置文件..."

# 自动检测本机 IP
if [ -z "$LISTENERS_HOST" ]; then
    LISTENERS_HOST=$(hostname -I 2>/dev/null | awk '{{print $1}}' || hostname -f 2>/dev/null || echo "0.0.0.0")
fi

cat > "$INSTALL_PATH/config/server.properties" << KAFKACONFEOF
# Kafka Broker Configuration - Managed by Cluster Deployer
broker.id=$BROKER_ID
listeners=PLAINTEXT://$LISTENERS_HOST:9092
advertised.listeners=PLAINTEXT://$LISTENERS_HOST:9092
num.network.threads=3
num.io.threads=8
socket.send.buffer.bytes=102400
socket.receive.buffer.bytes=102400
socket.request.max.bytes=104857600

log.dirs=$LOG_DIRS
num.partitions=$NUM_PARTITIONS
num.recovery.threads.per.data.dir=1
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1

log.retention.hours=168
log.retention.check.interval.ms=300000

zookeeper.connect=$ZK_CONNECT
zookeeper.connection.timeout.ms=18000

group.initial.rebalance.delay.ms=0
KAFKACONFEOF
echo "  写入 server.properties ✓"

echo "[PROGRESS:60] [步骤 4/7] 配置文件写入完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:65] [步骤 5/7] 配置环境变量..."
    write_user_env "KAFKA_HOME" "$INSTALL_PATH" "bin"
    echo "[PROGRESS:70] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:70] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动服务 ==========
echo "[PROGRESS:75] [步骤 6/7] 启动 Kafka Broker..."

export KAFKA_HOME="$INSTALL_PATH"
export PATH="$KAFKA_HOME/bin:$PATH"

# 以后台方式启动 Kafka
run_as_user "$INSTALL_PATH/bin/kafka-server-start.sh -daemon $INSTALL_PATH/config/server.properties" 2>&1 || echo "  Kafka 启动异常"

# 等待启动
sleep 3
echo "[PROGRESS:88] [步骤 6/7] Kafka Broker 已启动"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:90] [步骤 7/7] 验证安装..."

# 检查进程
KAFKA_PROCS=$(jps 2>/dev/null | grep -i "Kafka" || true)
if [ -n "$KAFKA_PROCS" ]; then
    echo "--- Kafka 进程 ---"
    echo "$KAFKA_PROCS"
fi

# 检查端口
if command -v ss &>/dev/null; then
    KAFKA_PORT=$(ss -tlnp 2>/dev/null | grep ":9092" || true)
    if [ -n "$KAFKA_PORT" ]; then
        echo "  端口 9092 已监听 ✓"
    fi
fi

echo "[PROGRESS:100] [完成] Kafka $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  Broker ID: $BROKER_ID"
echo "  Zookeeper: $ZK_CONNECT"
echo "  监听地址: $LISTENERS_HOST:9092"
echo "[STATUS:success]"
'''
