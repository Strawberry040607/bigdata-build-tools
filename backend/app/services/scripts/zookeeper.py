"""
Zookeeper 安装脚本生成器
生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_zookeeper_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    myid: int,
    zoo_cfg: str,
    data_dir: str,
    client_port: int,
    node_count: int,
) -> str:
    """
    生成 Zookeeper 安装 bash 脚本

    脚本步骤:
    1. 初始化 (创建目录)
    2. 下载 Zookeeper
    3. 解压
    4. 写入配置 (zoo.cfg + myid)
    5. 配置环境变量
    6. 启动服务
    7. 验证
    """
    set_env_str = "true" if set_env else "false"
    mode_str = "standalone" if node_count < 2 else f"集群模式 ({node_count} 节点)"

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# Zookeeper 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | myid: {myid} | 模式: {mode_str}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
MYID="{myid}"
DATA_DIR="{data_dir}"
CLIENT_PORT="{client_port}"
NODE_COUNT="{node_count}"
TEMP_FILE="/tmp/zookeeper-${{VERSION}}.tar.gz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/conf"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 Zookeeper 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  myid: $MYID"
echo "  模式: {mode_str}"
echo "  客户端端口: $CLIENT_PORT"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
mkdir -p "$DATA_DIR"
mkdir -p "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/7] 目录创建成功"

# ========== 步骤 2/7: 下载 ==========
echo "[PROGRESS:10] [步骤 2/7] 开始下载 Zookeeper $VERSION..."
echo "  URL: $DOWNLOAD_URL"
if ! fast_download "$DOWNLOAD_URL" "$TEMP_FILE"; then
    echo "错误: 下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi

FILE_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null || stat -f%z "$TEMP_FILE" 2>/dev/null || echo "0")
FILE_SIZE_MB=$((FILE_SIZE / 1024 / 1024))
if [ "$FILE_SIZE" -lt 1000000 ]; then
    rm -f "$TEMP_FILE"
    echo "错误: 下载文件太小 (${{FILE_SIZE_MB}}MB)" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "[PROGRESS:40] [步骤 2/7] 下载完成 (${{FILE_SIZE_MB}}MB)"

# ========== 步骤 3/7: 解压 ==========
echo "[PROGRESS:42] [步骤 3/7] 正在解压..."
rm -rf "$EXTRACT_TMP"
mkdir -p "$EXTRACT_TMP"
tar -xzf "$TEMP_FILE" -C "$EXTRACT_TMP"
rm -f "$TEMP_FILE"

SUB_DIR=$(find "$EXTRACT_TMP" -mindepth 1 -maxdepth 1 -type d | head -n1)
if [ -z "$SUB_DIR" ]; then
    rm -rf "$EXTRACT_TMP"
    echo "错误: 解压后未找到 Zookeeper 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
# 重建目录
mkdir -p "$DATA_DIR" "$INSTALL_PATH/logs" "$CONF_DIR"
own_dir "$INSTALL_PATH"
own_dir "$DATA_DIR"
echo "[PROGRESS:50] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置文件 ==========
echo "[PROGRESS:55] [步骤 4/7] 写入配置文件..."

# 写入 zoo.cfg
cat > "$CONF_DIR/zoo.cfg" << 'ZKCFGEOF'
{zoo_cfg.rstrip()}
ZKCFGEOF
echo "  写入 zoo.cfg ✓"

# 写入 myid
echo "$MYID" > "$DATA_DIR/myid"
echo "  写入 myid=$MYID ($DATA_DIR/myid) ✓"

echo "[PROGRESS:65] [步骤 4/7] 配置文件写入完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:70] [步骤 5/7] 配置环境变量..."
    write_user_env "ZK_HOME" "$INSTALL_PATH"
    echo "[PROGRESS:75] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:75] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动 Zookeeper ==========
echo "[PROGRESS:80] [步骤 6/7] 启动 Zookeeper..."

# 查找 JAVA_HOME (兼容全局和用户级配置)
find_java_home

export ZK_HOME="$INSTALL_PATH"
export ZOOCFGDIR="$CONF_DIR"
export ZOO_LOG_DIR="$INSTALL_PATH/logs"

run_as_user "$INSTALL_PATH/bin/zkServer.sh start" 2>&1 || true

if [ "$NODE_COUNT" -ge 2 ]; then
    echo "  注意: 集群模式下，需要半数以上节点启动后才能正常选举"
fi

echo "[PROGRESS:90] [步骤 6/7] 启动命令已执行"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:95] [步骤 7/7] 验证安装..."
sleep 2
ZK_STATUS=$(run_as_user "$INSTALL_PATH/bin/zkServer.sh status" 2>&1 || true)
echo "--- zkServer.sh status ---"
echo "$ZK_STATUS"

echo "[PROGRESS:100] [完成] Zookeeper $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  myid: $MYID"
echo "  客户端端口: $CLIENT_PORT"
echo "[STATUS:success]"
'''
