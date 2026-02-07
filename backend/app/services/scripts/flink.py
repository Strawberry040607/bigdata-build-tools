"""
Flink 安装脚本生成器
支持部署模式:
- standalone: Flink 自带集群 (JobManager + TaskManager)
- yarn: 依赖 Hadoop YARN (per-job / session / application 模式)
- local: 本地单机

生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_flink_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    deploy_mode: str,
    role: str = "all",
    jobmanager_host: str = "",
    taskmanager_slots: int = 0,
    taskmanager_memory: str = "",
    jobmanager_memory: str = "",
) -> str:
    """
    生成 Flink 安装 bash 脚本

    Args:
        deploy_mode: standalone / yarn / local
        role: standalone 模式 - jobmanager / taskmanager / all
        jobmanager_host: JobManager 地址 (standalone)
        taskmanager_slots: TaskManager slot 数 (0=自动)
        taskmanager_memory: TaskManager 内存 (如 "2048m")
        jobmanager_memory: JobManager 内存 (如 "1024m")
    """
    dl_func = download_function()
    user_func = user_setup_function()
    set_env_str = "true" if set_env else "false"

    # flink-conf.yaml 配置
    flink_conf = _build_flink_conf(deploy_mode, jobmanager_host, taskmanager_slots,
                                    taskmanager_memory, jobmanager_memory)

    return f'''#!/bin/bash
# Flink 安装脚本 - 由 Cluster Deployer 自动生成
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
JOBMANAGER_HOST="{jobmanager_host}"
TEMP_FILE="/tmp/flink-${{VERSION}}.tgz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/conf"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 Flink 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  部署模式: $DEPLOY_MODE"
echo "  角色: $ROLE"
if [ "$DEPLOY_MODE" = "standalone" ]; then
    echo "  JobManager: $JOBMANAGER_HOST"
fi

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH" "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/7] 目录创建成功"

# 检查 JAVA_HOME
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
echo "[PROGRESS:10] [步骤 2/7] 开始下载 Flink $VERSION..."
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
    echo "错误: 解压后未找到 Flink 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
mkdir -p "$INSTALL_PATH/logs"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:45] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置 ==========
echo "[PROGRESS:50] [步骤 4/7] 写入配置文件..."

cat > "$CONF_DIR/flink-conf.yaml" << 'FLINKCONFEOF'
{flink_conf}
FLINKCONFEOF
echo "  写入 flink-conf.yaml ✓"

# masters 文件 (standalone)
if [ "$DEPLOY_MODE" = "standalone" ] && [ -n "$JOBMANAGER_HOST" ]; then
    echo "$JOBMANAGER_HOST:8081" > "$CONF_DIR/masters"
    echo "  写入 masters ✓"
fi

own_dir "$INSTALL_PATH"
echo "[PROGRESS:60] [步骤 4/7] 配置完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:65] [步骤 5/7] 配置环境变量..."
    write_user_env "FLINK_HOME" "$INSTALL_PATH"
    echo "[PROGRESS:70] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:70] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动服务 ==========
echo "[PROGRESS:75] [步骤 6/7] 启动 Flink 服务..."

export FLINK_HOME="$INSTALL_PATH"
export PATH="$FLINK_HOME/bin:$PATH"

if [ "$DEPLOY_MODE" = "standalone" ]; then
    if [ "$ROLE" = "jobmanager" ] || [ "$ROLE" = "all" ]; then
        echo "  启动 JobManager..."
        run_as_user "$INSTALL_PATH/bin/jobmanager.sh start" 2>&1 || echo "  JobManager 启动异常"
    fi
    if [ "$ROLE" = "taskmanager" ] || [ "$ROLE" = "all" ]; then
        echo "  启动 TaskManager..."
        run_as_user "$INSTALL_PATH/bin/taskmanager.sh start" 2>&1 || echo "  TaskManager 启动异常"
    fi
elif [ "$DEPLOY_MODE" = "yarn" ]; then
    echo "  YARN 模式: 通过 flink run -m yarn-cluster 提交作业，无需启动常驻服务"
    echo "  也可启动 YARN Session: flink yarn-session -d"
fi

echo "[PROGRESS:90] [步骤 6/7] 服务启动完成"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:95] [步骤 7/7] 验证安装..."

FLINK_VER=$("$INSTALL_PATH/bin/flink" --version 2>&1 || true)
echo "--- flink --version ---"
echo "$FLINK_VER"

FLINK_PROCS=$(jps 2>/dev/null | grep -E "StandaloneSessionClusterEntrypoint|TaskManagerRunner" || true)
if [ -n "$FLINK_PROCS" ]; then
    echo "--- Flink 进程 ---"
    echo "$FLINK_PROCS"
fi

echo "[PROGRESS:100] [完成] Flink $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  模式: $DEPLOY_MODE"
echo "  角色: $ROLE"
echo "[STATUS:success]"
'''


def _build_flink_conf(deploy_mode: str, jobmanager_host: str,
                       taskmanager_slots: int, taskmanager_memory: str,
                       jobmanager_memory: str) -> str:
    """生成 flink-conf.yaml 内容"""
    lines = [
        "# Flink Configuration - Managed by Cluster Deployer",
    ]

    if deploy_mode == "standalone":
        lines.append(f"jobmanager.rpc.address: {jobmanager_host or 'localhost'}")
    elif deploy_mode == "yarn":
        lines.append("# YARN 模式下由 YARN 分配 JobManager")
    else:
        lines.append("jobmanager.rpc.address: localhost")

    lines.append("jobmanager.rpc.port: 6123")
    lines.append("jobmanager.bind-host: 0.0.0.0")
    lines.append("taskmanager.bind-host: 0.0.0.0")
    lines.append(f"jobmanager.memory.process.size: {jobmanager_memory or '1600m'}")
    lines.append(f"taskmanager.memory.process.size: {taskmanager_memory or '1728m'}")

    if taskmanager_slots > 0:
        lines.append(f"taskmanager.numberOfTaskSlots: {taskmanager_slots}")
    else:
        lines.append("taskmanager.numberOfTaskSlots: 1")

    lines.append("parallelism.default: 1")
    lines.append("rest.port: 8081")
    lines.append("rest.bind-address: 0.0.0.0")

    if deploy_mode == "yarn":
        lines.append("execution.target: yarn-per-job")

    # History Server
    lines.append("jobmanager.archive.fs.dir: file:///tmp/flink-completed-jobs")
    lines.append("historyserver.archive.fs.dir: file:///tmp/flink-completed-jobs")

    return "\n".join(lines)
