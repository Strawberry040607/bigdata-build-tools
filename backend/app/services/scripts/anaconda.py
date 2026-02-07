"""
Anaconda 安装脚本生成器
生成完整的 bash 脚本，由 Agent 的 execute_script 执行

Anaconda 使用 .sh 安装器 (非 tarball)，用 -b 批量模式静默安装
"""
from app.services.scripts.common import download_function, user_setup_function


def generate_anaconda_install_script(
    version: str,
    download_url: str,
    install_path: str,
    set_env: bool,
    configure_mirror: bool,
) -> str:
    """
    生成 Anaconda 安装 bash 脚本

    脚本步骤:
    1. 初始化 (创建目录, 检查环境)
    2. 下载 Anaconda 安装器
    3. 静默安装 (-b 批量模式)
    4. 配置环境变量
    5. 配置国内镜像源 (可选)
    6. 验证安装
    """
    set_env_str = "true" if set_env else "false"
    mirror_str = "true" if configure_mirror else "false"

    dl_func = download_function()
    user_func = user_setup_function()

    mirror_block = _build_mirror_config(install_path) if configure_mirror else ""

    return f'''#!/bin/bash
# Anaconda 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version}
set -euo pipefail
{dl_func}
{user_func}

VERSION="{version}"
DOWNLOAD_URL="{download_url}"
INSTALL_PATH="{install_path}"
SET_ENV="{set_env_str}"
CONFIGURE_MIRROR="{mirror_str}"
TEMP_FILE="/tmp/Anaconda3-${{VERSION}}-Linux-x86_64.sh"

# ========== 步骤 1/6: 初始化 ==========
echo "[PROGRESS:5] [步骤 1/6] 初始化 Anaconda 部署..."
echo "  版本: $VERSION"
echo "  安装路径: $INSTALL_PATH"
echo "  配置环境变量: $SET_ENV"
echo "  配置镜像源: $CONFIGURE_MIRROR"

setup_deploy_user

safe_path_check "$INSTALL_PATH"
# 检查是否已安装
if [ -f "$INSTALL_PATH/bin/conda" ]; then
    echo "  警告: $INSTALL_PATH 已存在 Anaconda，将覆盖安装"
    rm -rf "$INSTALL_PATH"
fi

echo "[PROGRESS:8] [步骤 1/6] 初始化完成"

# ========== 步骤 2/6: 下载 ==========
echo "[PROGRESS:10] [步骤 2/6] 开始下载 Anaconda $VERSION..."
echo "  URL: $DOWNLOAD_URL"
if ! fast_download "$DOWNLOAD_URL" "$TEMP_FILE"; then
    echo "错误: 下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi

# 验证文件大小 (Anaconda 安装器通常 > 800MB)
FILE_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null || stat -f%z "$TEMP_FILE" 2>/dev/null || echo "0")
FILE_SIZE_MB=$((FILE_SIZE / 1024 / 1024))
if [ "$FILE_SIZE" -lt 100000000 ]; then
    rm -f "$TEMP_FILE"
    echo "错误: 下载文件太小 (${{FILE_SIZE_MB}}MB)，可能下载失败" >&2
    echo "[STATUS:failed]"
    exit 1
fi
echo "[PROGRESS:40] [步骤 2/6] 下载完成 (${{FILE_SIZE_MB}}MB)"

# ========== 步骤 3/6: 静默安装 ==========
echo "[PROGRESS:45] [步骤 3/6] 正在安装 Anaconda (静默模式)..."
echo "  这可能需要几分钟时间..."

chmod +x "$TEMP_FILE"
bash "$TEMP_FILE" -b -p "$INSTALL_PATH"

if [ ! -f "$INSTALL_PATH/bin/conda" ]; then
    rm -f "$TEMP_FILE"
    echo "错误: Anaconda 安装失败，conda 可执行文件不存在" >&2
    echo "[STATUS:failed]"
    exit 1
fi

rm -f "$TEMP_FILE"
own_dir "$INSTALL_PATH"
echo "[PROGRESS:65] [步骤 3/6] Anaconda 安装完成 -> $INSTALL_PATH"

# ========== 步骤 4/6: 配置环境变量 ==========
if [ "$SET_ENV" = "true" ]; then
    echo "[PROGRESS:70] [步骤 4/6] 配置环境变量..."
    write_user_env "ANACONDA_HOME" "$INSTALL_PATH"

    # 初始化 conda (写入 shell 配置)
    run_as_user "$INSTALL_PATH/bin/conda init bash" 2>&1 || true
    echo "[PROGRESS:75] [步骤 4/6] 环境变量配置完成"
else
    echo "[PROGRESS:75] [步骤 4/6] 跳过环境变量配置"
fi

# ========== 步骤 5/6: 配置镜像源 ==========
if [ "$CONFIGURE_MIRROR" = "true" ]; then
    echo "[PROGRESS:80] [步骤 5/6] 配置国内镜像源..."
{mirror_block}
    echo "[PROGRESS:88] [步骤 5/6] 镜像源配置完成"
else
    echo "[PROGRESS:88] [步骤 5/6] 跳过镜像源配置"
fi

# ========== 步骤 6/6: 验证 ==========
echo "[PROGRESS:90] [步骤 6/6] 验证安装..."
CONDA_VER=$("$INSTALL_PATH/bin/conda" --version 2>&1 || true)
PYTHON_VER=$("$INSTALL_PATH/bin/python" --version 2>&1 || true)
echo "--- conda --version ---"
echo "$CONDA_VER"
echo "--- python --version ---"
echo "$PYTHON_VER"

echo "[PROGRESS:100] [完成] Anaconda $VERSION 安装成功"
echo "  路径: $INSTALL_PATH"
echo "  Conda: $CONDA_VER"
echo "  Python: $PYTHON_VER"
echo "[STATUS:success]"
'''


def _build_mirror_config(install_path: str) -> str:
    """生成清华镜像源配置的 bash 代码"""
    return f'''    # 写入 .condarc 配置清华镜像
    CONDARC_PATH="$INSTALL_PATH/.condarc"

    # 对于非 root 用户，同时写入用户目录
    if [ "$DEPLOY_USER" != "root" ]; then
        USER_HOME=$(eval echo "~$DEPLOY_USER")
        CONDARC_PATH="$USER_HOME/.condarc"
    else
        CONDARC_PATH="$HOME/.condarc"
    fi

    cat > "$CONDARC_PATH" << 'CONDAEOF'
channels:
  - defaults
show_channel_urls: true
default_channels:
  - https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main
  - https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/r
  - https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/msys2
custom_channels:
  conda-forge: https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud
  pytorch: https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud
  bioconda: https://mirrors.tuna.tsinghua.edu.cn/anaconda/cloud
CONDAEOF

    if [ "$DEPLOY_USER" != "root" ]; then
        chown "$DEPLOY_USER:$DEPLOY_USER" "$CONDARC_PATH"
    fi
    echo "  .condarc 写入 $CONDARC_PATH ✓"

    # 清除缓存索引
    run_as_user "$INSTALL_PATH/bin/conda clean -i -y" 2>&1 || true
    echo "  镜像索引已刷新 ✓"'''
