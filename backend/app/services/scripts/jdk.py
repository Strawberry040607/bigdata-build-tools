"""
JDK 安装脚本生成器
生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_jdk_install_script(
    vendor: str,
    vendor_name: str,
    version: str,
    full_version: str,
    download_url: str,
    install_path: str,
    set_env: bool = True,
) -> str:
    """
    生成 JDK 安装 bash 脚本

    脚本步骤:
    1. 初始化 (创建目录)
    2. 下载 JDK
    3. 解压
    4. 配置环境变量
    5. 验证安装
    """
    set_env_str = "true" if set_env else "false"

    dl_func = download_function()
    user_func = user_setup_function()

    return f'''#!/bin/bash
# JDK 安装脚本 - 由 Cluster Deployer 自动生成
# 发行版: {vendor_name} | 版本: {version} ({full_version})
set -euo pipefail
{dl_func}
{user_func}

VENDOR="{vendor}"
VERSION="{version}"
FULL_VERSION="{full_version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
TEMP_FILE="/tmp/jdk_${{VENDOR}}_${{VERSION}}.tar.gz"
EXTRACT_TMP="${{INSTALL_PATH}}_extract_tmp"

# ========== 步骤 1/5: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/5] 初始化安装任务..."
echo "  发行版: {vendor_name}"
echo "  版本: $VERSION ($FULL_VERSION)"
echo "  安装路径: $INSTALL_PATH"
echo "  配置环境变量: $SET_ENV"
echo "  下载地址: $DOWNLOAD_URL"

safe_path_check "$INSTALL_PATH"
mkdir -p "$INSTALL_PATH"
setup_deploy_user
echo "[PROGRESS:8] [步骤 1/5] 目录创建成功"

# ========== 步骤 2/5: 下载 ==========
echo "[PROGRESS:10] [步骤 2/5] 开始下载 JDK..."
echo "  URL: $DOWNLOAD_URL"
if ! fast_download "$DOWNLOAD_URL" "$TEMP_FILE"; then
    echo "错误: 下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi

# 验证下载文件大小
FILE_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null || stat -f%z "$TEMP_FILE" 2>/dev/null || echo "0")
FILE_SIZE_MB=$((FILE_SIZE / 1024 / 1024))
if [ "$FILE_SIZE" -lt 1000000 ]; then
    rm -f "$TEMP_FILE"
    echo "错误: 下载文件太小 (${{FILE_SIZE_MB}}MB)，可能下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "[PROGRESS:45] [步骤 2/5] 下载完成 (${{FILE_SIZE_MB}}MB)"

# ========== 步骤 3/5: 解压 ==========
echo "[PROGRESS:50] [步骤 3/5] 正在解压..."
rm -rf "$EXTRACT_TMP"
mkdir -p "$EXTRACT_TMP"
tar -xzf "$TEMP_FILE" -C "$EXTRACT_TMP"
rm -f "$TEMP_FILE"

# 找到解压后的子目录并移动到安装路径
SUB_DIR=$(find "$EXTRACT_TMP" -mindepth 1 -maxdepth 1 -type d | head -n1)
if [ -z "$SUB_DIR" ]; then
    rm -rf "$EXTRACT_TMP"
    echo "错误: 解压后未找到 JDK 目录" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -rf "$INSTALL_PATH"
mv "$SUB_DIR" "$INSTALL_PATH"
rm -rf "$EXTRACT_TMP"
echo "[PROGRESS:65] [步骤 3/5] 解压完成 -> $INSTALL_PATH"

# ========== 步骤 4/5: 配置环境变量 + 目录归属 ==========
own_dir "$INSTALL_PATH"

if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:70] [步骤 4/5] 配置环境变量..."
    write_user_env "JAVA_HOME" "$INSTALL_PATH"
    echo "[PROGRESS:80] [步骤 4/5] 环境变量配置完成"
else
    echo "[PROGRESS:80] [步骤 4/5] 跳过环境变量配置"
fi

# ========== 步骤 5/5: 验证 ==========
echo "[PROGRESS:90] [步骤 5/5] 验证安装..."
JAVA_BIN="$INSTALL_PATH/bin/java"

if [ ! -f "$JAVA_BIN" ]; then
    echo "错误: 找不到 java 可执行文件: $JAVA_BIN" >&2
    echo "[STATUS:failed]"
    exit 1
fi

JAVA_VER=$("$JAVA_BIN" -version 2>&1 || true)
echo "--- java -version ---"
echo "$JAVA_VER"

echo "[PROGRESS:100] [完成] JDK 安装成功"
echo "  路径: $INSTALL_PATH"
echo "[STATUS:success]"
'''
