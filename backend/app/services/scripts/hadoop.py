"""
Hadoop 安装脚本生成器
生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_hadoop_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    roles: list[str],
    configs: dict[str, str],
    namenode_host: str,
    is_namenode: bool,
) -> str:
    """
    生成 Hadoop 安装 bash 脚本

    脚本步骤:
    1. 初始化 (创建目录)
    2. 下载 Hadoop
    3. 解压
    4. 写入配置文件
    5. 配置环境变量
    6. 启动服务
    7. 验证
    """
    set_env_str = "true" if set_env else "false"
    roles_str = ",".join(roles)

    # 构建配置文件写入部分
    config_writes = _build_config_writes(configs)

    # 构建角色启动部分
    role_starts = _build_role_starts(roles, is_namenode, install_path)

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# Hadoop 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | 角色: {roles_str}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
NAMENODE_HOST="{namenode_host}"
IS_NAMENODE="{str(is_namenode).lower()}"
TEMP_FILE="/tmp/hadoop-${{VERSION}}.tar.gz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"
CONF_DIR="${{INSTALL_PATH}}/etc/hadoop"

# ========== 步骤 1/7: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/7] 初始化 Hadoop 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  角色: {roles_str}"
echo "  NameNode: $NAMENODE_HOST"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH/tmp"
mkdir -p "$INSTALL_PATH/data/namenode"
mkdir -p "$INSTALL_PATH/data/datanode"
mkdir -p "$INSTALL_PATH/logs"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/7] 目录创建成功"

# ========== 步骤 2/7: 下载 ==========
echo "[PROGRESS:10] [步骤 2/7] 开始下载 Hadoop $VERSION..."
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
    echo "错误: 解压后未找到 Hadoop 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
# 重建数据目录 (被 rm -rf 删除了)
mkdir -p "$INSTALL_PATH/tmp" "$INSTALL_PATH/data/namenode" "$INSTALL_PATH/data/datanode" "$INSTALL_PATH/logs"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:45] [步骤 3/7] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/7: 写入配置文件 ==========
echo "[PROGRESS:50] [步骤 4/7] 写入配置文件..."
{config_writes}
echo "[PROGRESS:60] [步骤 4/7] 配置文件写入完成"

# ========== 步骤 5/7: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:65] [步骤 5/7] 配置环境变量..."
    write_user_env "HADOOP_HOME" "$INSTALL_PATH" "bin sbin"
    echo "[PROGRESS:70] [步骤 5/7] 环境变量配置完成"
else
    echo "[PROGRESS:70] [步骤 5/7] 跳过环境变量配置"
fi

# ========== 步骤 6/7: 启动服务 ==========
echo "[PROGRESS:75] [步骤 6/7] 启动 Hadoop 服务..."

# 设置运行环境
export HADOOP_HOME="$INSTALL_PATH"
export PATH="$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$PATH"

# 查找 JAVA_HOME (兼容全局和用户级配置)
find_java_home

{role_starts}

echo "[PROGRESS:90] [步骤 6/7] 服务启动完成"

# ========== 步骤 7/7: 验证 ==========
echo "[PROGRESS:95] [步骤 7/7] 验证安装..."
HADOOP_VER=$("$INSTALL_PATH/bin/hadoop" version 2>&1 || true)
echo "--- hadoop version ---"
echo "$HADOOP_VER"

echo "[PROGRESS:100] [完成] Hadoop $VERSION 部署成功"
echo "  路径: $INSTALL_PATH"
echo "  角色: {roles_str}"
echo "[STATUS:success]"
'''


def _build_config_writes(configs: dict[str, str]) -> str:
    """生成配置文件写入的 bash 代码段"""
    file_map = {
        "core_site_xml": "core-site.xml",
        "hdfs_site_xml": "hdfs-site.xml",
        "yarn_site_xml": "yarn-site.xml",
        "mapred_site_xml": "mapred-site.xml",
        "workers": "workers",
    }

    lines = []
    for key, filename in file_map.items():
        content = configs.get(key, "")
        if not content:
            continue
        # 用 heredoc 写入文件，避免转义问题
        lines.append(f'cat > "$CONF_DIR/{filename}" << \'CONFEOF\'')
        lines.append(content.rstrip())
        lines.append("CONFEOF")
        lines.append(f'echo "  写入 {filename} ✓"')

    # hadoop-env.sh 追加
    hadoop_env = configs.get("hadoop_env_sh", "")
    if hadoop_env:
        lines.append('echo "# === Added by Cluster Deployer ===" >> "$CONF_DIR/hadoop-env.sh"')
        lines.append('cat >> "$CONF_DIR/hadoop-env.sh" << \'CONFEOF\'')
        lines.append(hadoop_env.rstrip())
        lines.append("CONFEOF")
        lines.append('echo "  追加 hadoop-env.sh ✓"')

    return "\n".join(lines)


def _build_role_starts(roles: list[str], is_namenode: bool, install_path: str) -> str:
    """生成角色启动的 bash 代码段"""
    lines = []

    for role in roles:
        if role == "namenode":
            if is_namenode:
                lines.append(f'# 格式化 NameNode (仅首次)')
                lines.append(f'if [ ! -d "{install_path}/data/namenode/current" ]; then')
                lines.append(f'    echo "  格式化 NameNode..."')
                lines.append(f'    run_as_user "$INSTALL_PATH/bin/hdfs namenode -format -nonInteractive" 2>&1 || true')
                lines.append(f'    echo "  NameNode 格式化完成 ✓"')
                lines.append(f'else')
                lines.append(f'    echo "  NameNode 已格式化，跳过"')
                lines.append(f'fi')
            lines.append('echo "  启动 NameNode..."')
            lines.append('run_as_user "$INSTALL_PATH/bin/hdfs --daemon start namenode" || echo "  NameNode 启动异常"')

        elif role == "secondarynamenode":
            lines.append('echo "  启动 SecondaryNameNode..."')
            lines.append('run_as_user "$INSTALL_PATH/bin/hdfs --daemon start secondarynamenode" || echo "  2NN 启动异常"')

        elif role == "datanode":
            lines.append('echo "  启动 DataNode..."')
            lines.append('run_as_user "$INSTALL_PATH/bin/hdfs --daemon start datanode" || echo "  DataNode 启动异常"')

        elif role == "resourcemanager":
            lines.append('echo "  启动 ResourceManager..."')
            lines.append('run_as_user "$INSTALL_PATH/bin/yarn --daemon start resourcemanager" || echo "  RM 启动异常"')

        elif role == "nodemanager":
            lines.append('echo "  启动 NodeManager..."')
            lines.append('run_as_user "$INSTALL_PATH/bin/yarn --daemon start nodemanager" || echo "  NM 启动异常"')

    return "\n".join(lines)
