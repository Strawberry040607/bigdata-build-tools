"""
Spark 安装脚本生成器
支持部署模式:
- standalone: Spark 自带集群管理 (Master + Worker)
- yarn: 依赖 Hadoop YARN (需要先安装 Hadoop)
- local: 本地单机模式

生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_spark_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    deploy_mode: str,
    role: str = "all",
    master_host: str = "",
    worker_hosts: list[str] = None,
    worker_cores: int = 0,
    worker_memory: str = "",
    history_server: bool = True,
) -> str:
    """
    生成 Spark 安装 bash 脚本

    Args:
        version: Spark 版本
        download_url: 下载地址
        install_path: 安装路径
        set_env: 是否配置环境变量
        deploy_mode: 部署模式 (standalone/yarn/local)
        role: 节点角色 - standalone 模式下: master/worker/all
        master_host: Master 节点地址 (standalone 模式)
        worker_hosts: Worker 节点列表 (standalone 模式, 写入 workers 文件)
        worker_cores: Worker 使用的核心数 (0=全部)
        worker_memory: Worker 使用的内存 (如 "2g", 空=默认)
        history_server: 是否启动 History Server
    """
    set_env_str = "true" if set_env else "false"
    history_str = "true" if history_server else "false"
    workers_str = "\\n".join(worker_hosts) if worker_hosts else ""

    # 生成 spark-env.sh 配置
    spark_env_lines = _build_spark_env(deploy_mode, master_host, worker_cores, worker_memory)

    # 生成 spark-defaults.conf 配置
    spark_defaults_lines = _build_spark_defaults(deploy_mode, master_host, install_path, history_server)

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# Spark 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | 模式: {deploy_mode} | 角色: {role}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
DEPLOY_MODE="{deploy_mode}"
ROLE="{role}"
MASTER_HOST="{master_host}"
HISTORY_SERVER="{history_str}"
TEMP_FILE="/tmp/spark-${{VERSION}}.tgz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/conf"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 Spark 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  部署模式: $DEPLOY_MODE"
echo "  节点角色: $ROLE"
if [ "$DEPLOY_MODE" = "standalone" ]; then
    echo "  Master: $MASTER_HOST"
fi

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/7] 目录创建成功"

# 查找 JAVA_HOME (兼容全局和用户级配置)
find_java_home
if [ -z "${{JAVA_HOME:-}}" ]; then
    echo "错误: JAVA_HOME 未设置，请先安装 JDK" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "  JAVA_HOME=$JAVA_HOME"

# YARN 模式检查 HADOOP_HOME
if [ "$DEPLOY_MODE" = "yarn" ]; then
    find_hadoop_home
    if [ -z "${{HADOOP_HOME:-}}" ]; then
        echo "错误: HADOOP_HOME 未设置，YARN 模式需要先安装 Hadoop" >&2
        echo "[STATUS:failed]"
        exit 1
    fi
    echo "  HADOOP_HOME=$HADOOP_HOME"
fi

# ========== 步骤 2/7: 下载 ==========
echo "[PROGRESS:10] [步骤 2/7] 开始下载 Spark $VERSION..."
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
    echo "错误: 解压后未找到 Spark 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
mkdir -p "$INSTALL_PATH/logs"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:45] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置文件 ==========
echo "[PROGRESS:50] [步骤 4/7] 写入配置文件..."

# spark-env.sh
cp "$CONF_DIR/spark-env.sh.template" "$CONF_DIR/spark-env.sh" 2>/dev/null || true
cat >> "$CONF_DIR/spark-env.sh" << 'SPARKENVEOF'
# === Added by Cluster Deployer ===
{spark_env_lines}
SPARKENVEOF
echo "  写入 spark-env.sh ✓"

# spark-defaults.conf
cp "$CONF_DIR/spark-defaults.conf.template" "$CONF_DIR/spark-defaults.conf" 2>/dev/null || true
cat > "$CONF_DIR/spark-defaults.conf" << 'DEFAULTSEOF'
# Spark Defaults - Managed by Cluster Deployer
{spark_defaults_lines}
DEFAULTSEOF
echo "  写入 spark-defaults.conf ✓"

# workers 文件 (standalone 模式)
if [ "$DEPLOY_MODE" = "standalone" ] && [ -n "{workers_str}" ]; then
    echo -e "{workers_str}" > "$CONF_DIR/workers"
    echo "  写入 workers ✓"
fi

echo "[PROGRESS:60] [步骤 4/7] 配置文件写入完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:65] [步骤 5/7] 配置环境变量..."
    write_user_env "SPARK_HOME" "$INSTALL_PATH" "bin sbin"
    echo "[PROGRESS:70] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:70] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动服务 ==========
echo "[PROGRESS:75] [步骤 6/7] 启动 Spark 服务..."

export SPARK_HOME="$INSTALL_PATH"
export PATH="$SPARK_HOME/bin:$SPARK_HOME/sbin:$PATH"

if [ "$DEPLOY_MODE" = "standalone" ]; then
    if [ "$ROLE" = "master" ] || [ "$ROLE" = "all" ]; then
        echo "  启动 Spark Master..."
        run_as_user "$INSTALL_PATH/sbin/start-master.sh" 2>&1 || echo "  Master 启动异常"
    fi
    if [ "$ROLE" = "worker" ] || [ "$ROLE" = "all" ]; then
        echo "  启动 Spark Worker..."
        run_as_user "$INSTALL_PATH/sbin/start-worker.sh spark://$MASTER_HOST:7077" 2>&1 || echo "  Worker 启动异常"
    fi
elif [ "$DEPLOY_MODE" = "yarn" ]; then
    echo "  YARN 模式: Spark 作业通过 spark-submit --master yarn 提交，无需启动常驻服务"
fi

# History Server
if [ "$HISTORY_SERVER" = "true" ]; then
    echo "  启动 Spark History Server..."
    if [ "$DEPLOY_MODE" = "yarn" ] && [ -n "${{HADOOP_HOME:-}}" ]; then
        run_as_user "$HADOOP_HOME/bin/hdfs dfs -mkdir -p /spark-history" 2>/dev/null || true
    else
        mkdir -p /tmp/spark-events
        own_dir /tmp/spark-events
    fi
    run_as_user "$INSTALL_PATH/sbin/start-history-server.sh" 2>&1 || echo "  History Server 启动异常"
fi

echo "[PROGRESS:90] [步骤 6/7] 服务启动完成"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:95] [步骤 7/7] 验证安装..."

SPARK_VER=$("$INSTALL_PATH/bin/spark-submit" --version 2>&1 | head -5 || true)
echo "--- spark-submit --version ---"
echo "$SPARK_VER"

# 检查进程
SPARK_PROCS=$(jps 2>/dev/null | grep -E "Master|Worker|HistoryServer" || true)
if [ -n "$SPARK_PROCS" ]; then
    echo "--- Spark 进程 ---"
    echo "$SPARK_PROCS"
fi

echo "[PROGRESS:100] [完成] Spark $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  模式: $DEPLOY_MODE"
echo "  角色: $ROLE"
echo "[STATUS:success]"
'''


def _build_spark_env(deploy_mode: str, master_host: str, worker_cores: int, worker_memory: str) -> str:
    """生成 spark-env.sh 配置内容"""
    lines = [
        'export JAVA_HOME="${JAVA_HOME:-/opt/module/jdk}"',
        'export SPARK_HOME="${SPARK_HOME:-/opt/module/spark}"',
        'export SPARK_LOG_DIR="$SPARK_HOME/logs"',
        'export SPARK_PID_DIR="$SPARK_HOME/pids"',
    ]

    if deploy_mode == "standalone":
        lines.append(f'export SPARK_MASTER_HOST="{master_host}"')
        lines.append('export SPARK_MASTER_PORT=7077')
        lines.append('export SPARK_MASTER_WEBUI_PORT=8080')
        lines.append('export SPARK_WORKER_WEBUI_PORT=8081')
        if worker_cores > 0:
            lines.append(f'export SPARK_WORKER_CORES={worker_cores}')
        if worker_memory:
            lines.append(f'export SPARK_WORKER_MEMORY={worker_memory}')

    elif deploy_mode == "yarn":
        lines.append('export HADOOP_CONF_DIR="${HADOOP_HOME:-/opt/module/hadoop}/etc/hadoop"')
        lines.append('export YARN_CONF_DIR="${HADOOP_HOME:-/opt/module/hadoop}/etc/hadoop"')

    return "\n".join(lines)


def _build_spark_defaults(deploy_mode: str, master_host: str, install_path: str, history_server: bool) -> str:
    """生成 spark-defaults.conf 配置内容"""
    lines = []

    if deploy_mode == "standalone":
        lines.append(f'spark.master                     spark://{master_host}:7077')
    elif deploy_mode == "yarn":
        lines.append('spark.master                     yarn')
        lines.append('spark.submit.deployMode          client')
    elif deploy_mode == "local":
        lines.append('spark.master                     local[*]')

    # 通用配置
    lines.append(f'spark.driver.memory              1g')
    lines.append(f'spark.executor.memory            1g')
    lines.append(f'spark.serializer                 org.apache.spark.serializer.KryoSerializer')

    # History Server
    if history_server:
        lines.append('spark.eventLog.enabled           true')
        if deploy_mode == "yarn":
            lines.append('spark.eventLog.dir               hdfs:///spark-history')
            lines.append('spark.history.fs.logDirectory    hdfs:///spark-history')
        else:
            lines.append('spark.eventLog.dir               file:///tmp/spark-events')
            lines.append('spark.history.fs.logDirectory    file:///tmp/spark-events')
        lines.append('spark.history.ui.port            18080')

    return "\n".join(lines)
