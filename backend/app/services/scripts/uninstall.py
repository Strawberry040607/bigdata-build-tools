"""
通用卸载脚本生成器
根据软件类型生成对应的卸载 bash 脚本
"""
from app.services.scripts.common import user_setup_function


def generate_uninstall_script(
    software_type: str,
    install_path: str,
    version: str = "",
    extra: dict = None,
) -> str:
    """
    生成通用卸载 bash 脚本

    Args:
        software_type: 软件类型 (jdk/hadoop/spark/zookeeper/mysql)
        install_path: 安装路径
        version: 版本号 (仅用于日志显示)
        extra: 额外参数 (如 mysql 的 data_dir)
    """
    extra = extra or {}
    user_func = user_setup_function()

    # 根据软件类型生成特定的清理逻辑
    specific_cleanup = _get_specific_cleanup(software_type, install_path, extra)

    return f'''#!/bin/bash
# 卸载脚本 - 由 Cluster Deployer 自动生成
# 软件: {software_type} {version} | 路径: {install_path}
set -euo pipefail
{user_func}

SOFTWARE_TYPE="{software_type}"
INSTALL_PATH="{install_path}"
VERSION="{version}"

# ========== 安全检查: 禁止删除系统关键目录 ==========
# 包管理器安装的软件 (redis/mysql) 无安装路径，跳过路径检查
PKG_MANAGED_TYPES="redis mysql"
SKIP_PATH_CHECK=false
for pt in $PKG_MANAGED_TYPES; do
    if [ "$SOFTWARE_TYPE" = "$pt" ]; then
        SKIP_PATH_CHECK=true
        break
    fi
done

if [ "$SKIP_PATH_CHECK" = "false" ]; then
    DANGEROUS_PATHS="/ /bin /boot /dev /etc /home /lib /lib64 /proc /root /run /sbin /srv /sys /tmp /usr /usr/bin /usr/lib /usr/local /var"
    for dp in $DANGEROUS_PATHS; do
        if [ "$INSTALL_PATH" = "$dp" ]; then
            echo "错误: 安装路径 '$INSTALL_PATH' 是系统关键目录，拒绝删除！" >&2
            echo "[STATUS:failed]"
            exit 1
        fi
    done
    if [ -z "$INSTALL_PATH" ] || [ "${{#INSTALL_PATH}}" -lt 4 ]; then
        echo "错误: 安装路径 '$INSTALL_PATH' 太短或为空，拒绝删除！" >&2
        echo "[STATUS:failed]"
        exit 1
    fi
fi

echo "[PROGRESS:5] 开始卸载 $SOFTWARE_TYPE $VERSION..."
echo "  安装路径: $INSTALL_PATH"

# ========== 步骤 1/4: 停止服务 ==========
echo "[PROGRESS:10] [步骤 1/4] 停止相关服务..."
{specific_cleanup["stop_services"]}
echo "[PROGRESS:25] [步骤 1/4] 服务已停止"

# ========== 步骤 2/4: 删除安装目录 ==========
echo "[PROGRESS:30] [步骤 2/4] 删除安装目录..."
if [ "$SKIP_PATH_CHECK" = "true" ]; then
    echo "  包管理器安装，无需删除目录"
elif [ -d "$INSTALL_PATH" ]; then
    rm -rf "$INSTALL_PATH"
    echo "  已删除: $INSTALL_PATH ✓"
else
    echo "  目录不存在: $INSTALL_PATH (已跳过)"
fi
{specific_cleanup["remove_extra_dirs"]}
echo "[PROGRESS:60] [步骤 2/4] 目录清理完成"

# ========== 步骤 3/4: 清理环境变量 ==========
echo "[PROGRESS:65] [步骤 3/4] 清理环境变量..."
{specific_cleanup["clean_env"]}
echo "[PROGRESS:85] [步骤 3/4] 环境变量已清理"

# ========== 步骤 4/4: 验证 ==========
echo "[PROGRESS:90] [步骤 4/4] 验证卸载..."
{specific_cleanup["verify"]}

echo "[PROGRESS:100] [完成] $SOFTWARE_TYPE $VERSION 卸载成功"
echo "[STATUS:success]"
'''


def _clean_env_block(env_key: str, old_profile_d_files: list[str]) -> str:
    """Generate unified env cleanup bash code for a given env key.
    Cleans from: /etc/profile (new) + /etc/profile.d/ (legacy) + ~/.bashrc (non-root)
    """
    rm_old = " ".join(f"/etc/profile.d/{f}" for f in old_profile_d_files)
    return f'''# 清理 /etc/profile (新方式)
sed -i '/# {env_key} - Managed by Cluster Deployer/,+2d' /etc/profile 2>/dev/null || true
# 清理 /etc/profile.d/ (旧方式兼容)
rm -f {rm_old}
# 清理 /etc/environment
sed -i '/^{env_key}=/d' /etc/environment 2>/dev/null || true
# 清理用户 .bashrc (非 root)
if [ "$DEPLOY_USER" != "root" ]; then
    BASHRC="$(eval echo "~$DEPLOY_USER")/.bashrc"
    sed -i '/# {env_key} - Managed by Cluster Deployer/,+2d' "$BASHRC" 2>/dev/null || true
fi
echo "  {env_key} 已清理"'''


def _get_specific_cleanup(software_type: str, install_path: str, extra: dict) -> dict:
    """根据软件类型返回特定的清理代码段"""

    if software_type == "jdk":
        return {
            "stop_services": '# JDK 无常驻服务\necho "  JDK 无需停止服务"',
            "remove_extra_dirs": "",
            "clean_env": _clean_env_block("JAVA_HOME", ["java_home.sh", "jdk.sh"]),
            "verify": '''if command -v java &>/dev/null; then
    echo "  警告: 系统仍可找到 java 命令 (可能来自其他安装)"
else
    echo "  java 命令已不可用 ✓"
fi''',
        }

    elif software_type == "hadoop":
        return {
            "stop_services": f'''# 停止 Hadoop 所有守护进程
if [ -x "{install_path}/sbin/stop-all.sh" ]; then
    run_as_user "{install_path}/sbin/stop-all.sh" 2>/dev/null || true
fi
# 逐个停止 (备选)
for daemon in namenode secondarynamenode datanode resourcemanager nodemanager; do
    run_as_user "{install_path}/bin/hdfs --daemon stop $daemon" 2>/dev/null || true
    run_as_user "{install_path}/bin/yarn --daemon stop $daemon" 2>/dev/null || true
done
echo "  Hadoop 服务已停止"''',
            "remove_extra_dirs": "",
            "clean_env": _clean_env_block("HADOOP_HOME", ["hadoop_home.sh", "hadoop.sh"]),
            "verify": '''if command -v hadoop &>/dev/null; then
    echo "  警告: hadoop 命令仍可用"
else
    echo "  hadoop 命令已不可用 ✓"
fi''',
        }

    elif software_type == "spark":
        return {
            "stop_services": f'''# 停止 Spark 所有服务
if [ -x "{install_path}/sbin/stop-all.sh" ]; then
    run_as_user "{install_path}/sbin/stop-all.sh" 2>/dev/null || true
fi
run_as_user "{install_path}/sbin/stop-history-server.sh" 2>/dev/null || true
echo "  Spark 服务已停止"''',
            "remove_extra_dirs": '# 清理 Spark 事件日志\nrm -rf /tmp/spark-events 2>/dev/null || true',
            "clean_env": _clean_env_block("SPARK_HOME", ["spark_home.sh", "spark.sh"]),
            "verify": '''if command -v spark-submit &>/dev/null; then
    echo "  警告: spark-submit 命令仍可用"
else
    echo "  spark-submit 已不可用 ✓"
fi''',
        }

    elif software_type == "zookeeper":
        data_dir = extra.get("data_dir", install_path + "/data")
        return {
            "stop_services": f'''# 停止 Zookeeper
if [ -x "{install_path}/bin/zkServer.sh" ]; then
    run_as_user "{install_path}/bin/zkServer.sh stop" 2>/dev/null || true
fi
echo "  Zookeeper 已停止"''',
            "remove_extra_dirs": f'''# 清理数据目录
if [ -d "{data_dir}" ] && [ "{data_dir}" != "{install_path}/data" ]; then
    rm -rf "{data_dir}"
    echo "  已删除数据目录: {data_dir}"
fi''',
            "clean_env": _clean_env_block("ZK_HOME", ["zk_home.sh", "zookeeper.sh"]),
            "verify": 'echo "  Zookeeper 已卸载 ✓"',
        }

    elif software_type == "flink":
        return {
            "stop_services": f'''# 停止 Flink
if [ -x "{install_path}/bin/jobmanager.sh" ]; then
    run_as_user "{install_path}/bin/jobmanager.sh stop" 2>/dev/null || true
fi
if [ -x "{install_path}/bin/taskmanager.sh" ]; then
    run_as_user "{install_path}/bin/taskmanager.sh stop" 2>/dev/null || true
fi
echo "  Flink 已停止"''',
            "remove_extra_dirs": '# 清理 Flink 日志\nrm -rf /tmp/flink-completed-jobs 2>/dev/null || true',
            "clean_env": _clean_env_block("FLINK_HOME", ["flink_home.sh", "flink.sh"]),
            "verify": '''if command -v flink &>/dev/null; then
    echo "  警告: flink 命令仍可用"
else
    echo "  flink 已不可用 ✓"
fi''',
        }

    elif software_type == "mysql":
        return {
            "stop_services": '''# 停止 MySQL
systemctl stop mysql 2>/dev/null || systemctl stop mysqld 2>/dev/null || true
echo "  MySQL 服务已停止"''',
            "remove_extra_dirs": '''# 清理 MySQL 数据和配置
rm -rf /var/lib/mysql 2>/dev/null || true
rm -f /etc/mysql/mysql.conf.d/cluster-deployer.cnf 2>/dev/null || true
rm -f /etc/mysql/conf.d/cluster-deployer.cnf 2>/dev/null || true
rm -f /etc/my.cnf.d/cluster-deployer.cnf 2>/dev/null || true
echo "  MySQL 数据和配置已清理"''',
            "clean_env": '''# MySQL 通过包管理器安装，用包管理器卸载
if command -v apt-get &>/dev/null; then
    apt-get purge -y mysql-server mysql-client mysql-common 2>/dev/null || true
    apt-get autoremove -y 2>/dev/null || true
elif command -v yum &>/dev/null; then
    yum remove -y mysql-community-server mysql-community-client 2>/dev/null || true
elif command -v dnf &>/dev/null; then
    dnf remove -y mysql-community-server mysql-community-client 2>/dev/null || true
fi
echo "  MySQL 包已卸载"''',
            "verify": '''if command -v mysql &>/dev/null; then
    echo "  警告: mysql 命令仍可用"
else
    echo "  mysql 已不可用 ✓"
fi''',
        }

    elif software_type == "redis":
        return {
            "stop_services": '''# 停止 Redis
systemctl stop redis 2>/dev/null || systemctl stop redis-server 2>/dev/null || true
echo "  Redis 服务已停止"''',
            "remove_extra_dirs": "",
            "clean_env": '''# Redis 通过源码编译或包管理器安装
if command -v apt-get &>/dev/null; then
    apt-get purge -y redis-server redis-tools 2>/dev/null || true
    apt-get autoremove -y 2>/dev/null || true
elif command -v yum &>/dev/null; then
    yum remove -y redis 2>/dev/null || true
elif command -v dnf &>/dev/null; then
    dnf remove -y redis 2>/dev/null || true
fi
echo "  Redis 已卸载"''',
            "verify": '''if command -v redis-server &>/dev/null; then
    echo "  警告: redis-server 命令仍可用"
else
    echo "  redis-server 已不可用 ✓"
fi''',
        }

    elif software_type == "kafka":
        return {
            "stop_services": f'''# 停止 Kafka
if [ -x "{install_path}/bin/kafka-server-stop.sh" ]; then
    run_as_user "{install_path}/bin/kafka-server-stop.sh" 2>/dev/null || true
fi
echo "  Kafka 已停止"''',
            "remove_extra_dirs": "",
            "clean_env": _clean_env_block("KAFKA_HOME", ["kafka_home.sh", "kafka.sh"]),
            "verify": 'echo "  Kafka 已卸载 ✓"',
        }

    elif software_type == "hbase":
        return {
            "stop_services": f'''# 停止 HBase
if [ -x "{install_path}/bin/stop-hbase.sh" ]; then
    run_as_user "{install_path}/bin/stop-hbase.sh" 2>/dev/null || true
fi
echo "  HBase 已停止"''',
            "remove_extra_dirs": "",
            "clean_env": _clean_env_block("HBASE_HOME", ["hbase_home.sh", "hbase.sh"]),
            "verify": 'echo "  HBase 已卸载 ✓"',
        }

    elif software_type == "anaconda":
        return {
            "stop_services": '# Anaconda 无常驻服务\necho "  Anaconda 无需停止服务"',
            "remove_extra_dirs": '''# 清理 conda init 残留
sed -i '/>>> conda initialize >>>/,/<<< conda initialize <<</d' /etc/profile /root/.bashrc 2>/dev/null || true''',
            "clean_env": _clean_env_block("CONDA_HOME", ["conda_home.sh"]),
            "verify": '''if command -v conda &>/dev/null; then
    echo "  警告: conda 命令仍可用"
else
    echo "  conda 已不可用 ✓"
fi''',
        }

    elif software_type == "flume":
        return {
            "stop_services": '''# 停止 Flume
pkill -f flume 2>/dev/null || true
echo "  Flume 已停止"''',
            "remove_extra_dirs": "",
            "clean_env": _clean_env_block("FLUME_HOME", ["flume_home.sh", "flume.sh"]),
            "verify": 'echo "  Flume 已卸载 ✓"',
        }

    # 未知类型: 通用卸载 (仍有安全检查保护)
    return {
        "stop_services": 'echo "  无特定服务需要停止"',
        "remove_extra_dirs": "",
        "clean_env": 'echo "  无特定环境变量需要清理"',
        "verify": 'echo "  卸载完成"',
    }
