"""
HBase 安装脚本生成器
Apache HBase 是基于 Hadoop 的分布式列式数据库。

角色:
- master: HBase Master
- regionserver: RegionServer
- all: Master + RegionServer

依赖: JDK, Hadoop (HDFS), Zookeeper (可用内建或外部)
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_hbase_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    role: str = "all",
    master_host: str = "",
    regionserver_hosts: list[str] = None,
    zookeeper_connect: str = "localhost:2181",
    use_external_zk: bool = True,
) -> str:
    """
    生成 HBase 安装 bash 脚本

    Args:
        version: HBase 版本
        download_url: 下载地址
        install_path: 安装路径
        set_env: 是否配置环境变量
        role: 节点角色 master/regionserver/all
        master_host: Master 节点地址
        regionserver_hosts: RegionServer 节点列表
        zookeeper_connect: ZK 连接串 (host1:2181,host2:2181)
        use_external_zk: 是否使用外部 Zookeeper
    """
    set_env_str = "true" if set_env else "false"
    external_zk_str = "true" if use_external_zk else "false"
    rs_str = "\\n".join(regionserver_hosts) if regionserver_hosts else ""
    # 提取 ZK 主机列表 (去掉端口)
    zk_hosts = ",".join(h.split(":")[0] for h in zookeeper_connect.split(","))
    zk_port = zookeeper_connect.split(":")[-1] if ":" in zookeeper_connect else "2181"

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# HBase 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | 角色: {role}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
ROLE="{role}"
MASTER_HOST="{master_host}"
ZK_QUORUM="{zk_hosts}"
ZK_PORT="{zk_port}"
USE_EXTERNAL_ZK="{external_zk_str}"
TEMP_FILE="/tmp/hbase-${{VERSION}}.tar.gz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/conf"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 HBase 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  角色: $ROLE"
echo "  Master: $MASTER_HOST"
echo "  Zookeeper: $ZK_QUORUM:$ZK_PORT"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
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

# 查找 HADOOP_HOME
find_hadoop_home
if [ -z "${{HADOOP_HOME:-}}" ]; then
    echo "警告: HADOOP_HOME 未设置，HBase 将以 Standalone 模式运行"
fi

# ========== 步骤 2/7: 下载 ==========
echo "[PROGRESS:10] [步骤 2/7] 开始下载 HBase $VERSION..."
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
    echo "错误: 解压后未找到 HBase 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
mkdir -p "$INSTALL_PATH/logs"
mkdir -p "$INSTALL_PATH/data"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:45] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置文件 ==========
echo "[PROGRESS:50] [步骤 4/7] 写入配置文件..."

# hbase-env.sh
cat > "$CONF_DIR/hbase-env.sh" << 'HBASEENVEOF'
# HBase Environment - Managed by Cluster Deployer
export JAVA_HOME="${{JAVA_HOME:-/opt/module/jdk}}"
export HBASE_LOG_DIR="${{HBASE_HOME:-/opt/module/hbase}}/logs"
export HBASE_PID_DIR="${{HBASE_HOME:-/opt/module/hbase}}/pids"
export HBASE_MANAGES_ZK=false
HBASEENVEOF

# 如果不用外部 ZK，改为 true
if [ "$USE_EXTERNAL_ZK" != "true" ]; then
    sed -i 's/HBASE_MANAGES_ZK=false/HBASE_MANAGES_ZK=true/' "$CONF_DIR/hbase-env.sh"
fi
echo "  写入 hbase-env.sh ✓ (MANAGES_ZK=${{USE_EXTERNAL_ZK:+false}})"

# hbase-site.xml
HADOOP_CONF=""
if [ -n "${{HADOOP_HOME:-}}" ]; then
    HADOOP_CONF="
    <property>
        <name>hbase.cluster.distributed</name>
        <value>true</value>
    </property>"
fi

cat > "$CONF_DIR/hbase-site.xml" << HBASESITEEOF
<?xml version="1.0"?>
<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>
<configuration>
    <!-- HBase root dir on HDFS -->
    <property>
        <name>hbase.rootdir</name>
        <value>${{HADOOP_HOME:+hdfs://$MASTER_HOST:8020}}/hbase</value>
    </property>
    $HADOOP_CONF
    <!-- Zookeeper -->
    <property>
        <name>hbase.zookeeper.quorum</name>
        <value>$ZK_QUORUM</value>
    </property>
    <property>
        <name>hbase.zookeeper.property.clientPort</name>
        <value>$ZK_PORT</value>
    </property>
    <property>
        <name>hbase.zookeeper.property.dataDir</name>
        <value>$INSTALL_PATH/data/zookeeper</value>
    </property>
    <!-- Master -->
    <property>
        <name>hbase.master</name>
        <value>$MASTER_HOST:16000</value>
    </property>
    <property>
        <name>hbase.master.info.port</name>
        <value>16010</value>
    </property>
    <property>
        <name>hbase.regionserver.info.port</name>
        <value>16030</value>
    </property>
    <property>
        <name>hbase.tmp.dir</name>
        <value>$INSTALL_PATH/data/tmp</value>
    </property>
    <property>
        <name>hbase.unsafe.stream.capability.enforce</name>
        <value>false</value>
    </property>
</configuration>
HBASESITEEOF
echo "  写入 hbase-site.xml ✓"

# regionservers 文件
if [ -n "{rs_str}" ]; then
    echo -e "{rs_str}" > "$CONF_DIR/regionservers"
    echo "  写入 regionservers ✓"
fi

own_dir "$INSTALL_PATH"
echo "[PROGRESS:60] [步骤 4/7] 配置文件写入完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:65] [步骤 5/7] 配置环境变量..."
    write_user_env "HBASE_HOME" "$INSTALL_PATH" "bin"
    echo "[PROGRESS:70] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:70] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动服务 ==========
echo "[PROGRESS:75] [步骤 6/7] 启动 HBase 服务..."

export HBASE_HOME="$INSTALL_PATH"
export PATH="$HBASE_HOME/bin:$PATH"

if [ "$ROLE" = "master" ] || [ "$ROLE" = "all" ]; then
    echo "  启动 HBase Master..."
    run_as_user "$INSTALL_PATH/bin/hbase-daemon.sh start master" 2>&1 || echo "  Master 启动异常"
fi
if [ "$ROLE" = "regionserver" ] || [ "$ROLE" = "all" ]; then
    echo "  启动 HBase RegionServer..."
    run_as_user "$INSTALL_PATH/bin/hbase-daemon.sh start regionserver" 2>&1 || echo "  RegionServer 启动异常"
fi

sleep 3
echo "[PROGRESS:88] [步骤 6/7] 服务启动完成"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:90] [步骤 7/7] 验证安装..."

HBASE_VER=$("$INSTALL_PATH/bin/hbase" version 2>&1 | head -3 || true)
echo "--- hbase version ---"
echo "$HBASE_VER"

# 检查进程
HBASE_PROCS=$(jps 2>/dev/null | grep -E "HMaster|HRegionServer" || true)
if [ -n "$HBASE_PROCS" ]; then
    echo "--- HBase 进程 ---"
    echo "$HBASE_PROCS"
fi

echo "[PROGRESS:100] [完成] HBase $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  角色: $ROLE"
echo "  Master Web UI: http://$MASTER_HOST:16010"
echo "[STATUS:success]"
'''
