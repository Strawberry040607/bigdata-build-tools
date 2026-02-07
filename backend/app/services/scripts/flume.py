"""
Flume 安装脚本生成器
Apache Flume 是一个分布式、可靠、高可用的日志收集、聚合和传输系统。

部署模式:
- standalone: 单节点 Agent (Source → Channel → Sink)

Flume Agent 不存在 Master/Slave 概念，每个节点独立运行一个 Agent 进程。
脚本只负责安装和配置基础环境，用户后续可自定义 flume-conf.properties。

生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_flume_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
) -> str:
    """
    生成 Flume 安装 bash 脚本

    Args:
        version: Flume 版本
        download_url: 下载地址
        install_path: 安装路径
        set_env: 是否配置环境变量
    """
    set_env_str = "true" if set_env else "false"

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# Flume 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
TEMP_FILE="/tmp/flume-${{VERSION}}.tar.gz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/conf"

# ========== 步骤 1/6: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/6] 初始化 Flume 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/6] 目录创建成功"

# 查找 JAVA_HOME
find_java_home
if [ -z "${{JAVA_HOME:-}}" ]; then
    echo "错误: JAVA_HOME 未设置，请先安装 JDK" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "  JAVA_HOME=$JAVA_HOME"

# ========== 步骤 2/6: 下载 ==========
echo "[PROGRESS:10] [步骤 2/6] 开始下载 Flume $VERSION..."
echo "  URL: $DOWNLOAD_URL"
if ! fast_download "$DOWNLOAD_URL" "$TEMP_FILE"; then
    echo "错误: 下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi

FILE_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null || stat -f%z "$TEMP_FILE" 2>/dev/null || echo "0")
FILE_SIZE_MB=$((FILE_SIZE / 1024 / 1024))
if [ "$FILE_SIZE" -lt 5000000 ]; then
    rm -f "$TEMP_FILE"
    echo "错误: 下载文件太小 (${{FILE_SIZE_MB}}MB)" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "[PROGRESS:35] [步骤 2/6] 下载完成 (${{FILE_SIZE_MB}}MB)"

# ========== 步骤 3/6: 解压 ==========
echo "[PROGRESS:40] [步骤 3/6] 正在解压..."
rm -rf "$EXTRACT_TMP"
mkdir -p "$EXTRACT_TMP"
tar -xzf "$TEMP_FILE" -C "$EXTRACT_TMP"
rm -f "$TEMP_FILE"

SUB_DIR=$(find "$EXTRACT_TMP" -mindepth 1 -maxdepth 1 -type d | head -n1)
if [ -z "$SUB_DIR" ]; then
    rm -rf "$EXTRACT_TMP"
    echo "错误: 解压后未找到 Flume 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
mkdir -p "$INSTALL_PATH/logs"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:50] [步骤 3/6] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/6: 写入配置文件 ==========
echo "[PROGRESS:55] [步骤 4/6] 写入配置文件..."

# flume-env.sh
cp "$CONF_DIR/flume-env.sh.template" "$CONF_DIR/flume-env.sh" 2>/dev/null || true
cat > "$CONF_DIR/flume-env.sh" << 'FLUMEENVEOF'
# Flume Environment - Managed by Cluster Deployer
export JAVA_HOME="${{JAVA_HOME:-/opt/module/jdk}}"
# JVM 参数 (可按需调整)
# export JAVA_OPTS="-Xms512m -Xmx1024m"
FLUMEENVEOF
echo "  写入 flume-env.sh ✓"

# 生成一个示例配置文件 (netcat source → memory channel → logger sink)
cat > "$CONF_DIR/flume-conf.properties.example" << 'FLUMECONFEOF'
# Flume Agent 示例配置 - netcat Source → memory Channel → logger Sink
# 使用方法: cp flume-conf.properties.example flume-conf.properties
# 启动命令: flume-ng agent -c conf -f conf/flume-conf.properties -n agent -Dflume.root.logger=INFO,console

agent.sources = netcat-source
agent.channels = memory-channel
agent.sinks = logger-sink

# Source: 监听 TCP 端口
agent.sources.netcat-source.type = netcat
agent.sources.netcat-source.bind = 0.0.0.0
agent.sources.netcat-source.port = 44444
agent.sources.netcat-source.channels = memory-channel

# Channel: 内存通道
agent.channels.memory-channel.type = memory
agent.channels.memory-channel.capacity = 10000
agent.channels.memory-channel.transactionCapacity = 1000

# Sink: 日志输出
agent.sinks.logger-sink.type = logger
agent.sinks.logger-sink.channel = memory-channel
FLUMECONFEOF
echo "  写入 flume-conf.properties.example ✓"

echo "[PROGRESS:65] [步骤 4/6] 配置文件写入完成"

# ========== 步骤 5/6: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:70] [步骤 5/6] 配置环境变量..."
    write_user_env "FLUME_HOME" "$INSTALL_PATH" "bin"
    echo "[PROGRESS:80] [步骤 5/6] 环境变量配置完成"
else
    echo "[PROGRESS:80] [步骤 5/6] 跳过环境变量配置"
fi

# ========== 步骤 6/6: 验证 ==========
echo "[PROGRESS:85] [步骤 6/6] 验证安装..."

export FLUME_HOME="$INSTALL_PATH"
export PATH="$FLUME_HOME/bin:$PATH"

FLUME_VER=$("$INSTALL_PATH/bin/flume-ng" version 2>&1 || true)
echo "--- flume-ng version ---"
echo "$FLUME_VER"

if echo "$FLUME_VER" | grep -qi "flume"; then
    echo "[PROGRESS:100] [完成] Flume $VERSION 部署成功"
    echo "  路径: $INSTALL_PATH"
    echo "  示例配置: $CONF_DIR/flume-conf.properties.example"
    echo "  启动命令: flume-ng agent -c conf -f conf/flume-conf.properties -n agent"
    echo "[STATUS:success]"
else
    echo "警告: 无法获取 Flume 版本信息，安装可能不完整"
    echo "[PROGRESS:100] [完成] Flume $VERSION 安装完成 (请检查)"
    echo "[STATUS:success]"
fi
'''
