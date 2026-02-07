"""
脚本公共模块 - 生成可复用的 bash 函数片段
根据用户选择的下载器生成对应的下载逻辑
"""
import json
import os

_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "downloader_config.json")
_CONFIG_PATH = os.path.abspath(_CONFIG_PATH)


def _load_config() -> dict:
    """读取部署配置 (下载器 + 部署用户)"""
    try:
        with open(_CONFIG_PATH, "r") as f:
            return json.load(f)
    except Exception:
        return {"preferred": "aria2c", "auto_install": True, "deploy_user": "root"}


def get_deploy_user() -> str:
    """获取当前配置的部署用户"""
    return _load_config().get("deploy_user", "root")


def user_setup_function() -> str:
    """
    生成用户检查/创建 + 目录归属的 bash 函数
    - 如果是 root 则跳过
    - 非 root 用户: 检测是否存在，不存在则 useradd
    - 提供 own_dir 函数用于 chown
    - 提供 run_as_user 函数用于 su - 执行命令
    """
    deploy_user = get_deploy_user()

    return f'''
# ========== 基础环境 ==========
umask 0022   # 确保目录 755 / 文件 644

# ========== 部署用户配置 ==========
DEPLOY_USER="{deploy_user}"

# 确保部署用户存在
setup_deploy_user() {{
    if [ "$DEPLOY_USER" = "root" ]; then
        echo "  部署用户: root (无需创建)"
        return 0
    fi

    if id "$DEPLOY_USER" &>/dev/null; then
        echo "  部署用户: $DEPLOY_USER (已存在)"
    else
        echo "  创建用户: $DEPLOY_USER..."
        useradd -m -s /bin/bash "$DEPLOY_USER"
        echo "  用户 $DEPLOY_USER 创建成功 ✓"
    fi
}}

# 设置目录权限与归属 (递归)
# own_dir /opt/module/jdk
own_dir() {{
    local dir="$1"
    if [ -d "$dir" ]; then
        # 递归设置: 目录 755, 文件 644
        find "$dir" -type d -exec chmod 755 {{}} +
        find "$dir" -type f -exec chmod 644 {{}} +
        # 恢复 bin/sbin/libexec 下可执行文件权限
        for sub in bin sbin libexec; do
            [ -d "$dir/$sub" ] && find "$dir/$sub" -type f -exec chmod 755 {{}} +
        done
        # 恢复 .sh 脚本的执行权限 (conf/ 等目录下的启停脚本)
        find "$dir" -type f -name "*.sh" -exec chmod 755 {{}} + 2>/dev/null || true
        # 设置用户归属
        if [ "$DEPLOY_USER" != "root" ]; then
            chown -R "$DEPLOY_USER:$DEPLOY_USER" "$dir"
        fi
    fi
}}

# 安全检查: 禁止对系统关键目录执行 rm -rf
# safe_path_check "/opt/module/jdk"  -> OK
# safe_path_check "/"                -> 拒绝并退出
safe_path_check() {{
    local target="$1"
    local DANGEROUS="/ /bin /boot /dev /etc /home /lib /lib32 /lib64 /libx32 /proc /root /run /sbin /snap /srv /sys /tmp /usr /usr/bin /usr/lib /usr/local /usr/sbin /var /var/lib /var/log /opt"
    for dp in $DANGEROUS; do
        if [ "$target" = "$dp" ]; then
            echo "错误: 路径 '$target' 是系统关键目录，拒绝操作！" >&2
            echo "[STATUS:failed]"
            exit 1
        fi
    done
    if [ -z "$target" ] || [ "${{#target}}" -lt 5 ]; then
        echo "错误: 路径 '$target' 太短或为空，拒绝操作！" >&2
        echo "[STATUS:failed]"
        exit 1
    fi
}}

# 以部署用户身份运行命令
# run_as_user "hdfs namenode -format"
run_as_user() {{
    local cmd="$1"
    if [ "$DEPLOY_USER" = "root" ]; then
        eval "$cmd"
    else
        su - "$DEPLOY_USER" -c "$cmd"
    fi
}}

# 写环境变量到 /etc/profile (root) 或 ~/.bashrc (非root)
# write_user_env "JAVA_HOME" "/opt/module/jdk"
# write_user_env "HADOOP_HOME" "/opt/module/hadoop" "bin sbin"  (自定义PATH子目录)
write_user_env() {{
    local key="$1"
    local value="$2"
    local subdirs="${{3:-bin}}"  # 默认只加 bin，可传 "bin sbin"

    # 构建 PATH 行
    local path_line="export PATH="
    for sd in $subdirs; do
        path_line+="\\$$key/$sd:"
    done
    path_line+="\\$PATH"

    local profile_file
    if [ "$DEPLOY_USER" = "root" ]; then
        profile_file="/etc/profile"
    else
        profile_file="$(eval echo "~$DEPLOY_USER")/.bashrc"
    fi

    # 先删除旧的同名配置 (标记行 + 后续 2 行)
    sed -i "/# $key - Managed by Cluster Deployer/,+2d" "$profile_file" 2>/dev/null || true

    # 追加新配置
    cat >> "$profile_file" << USERENVEOF
# $key - Managed by Cluster Deployer
export $key="$value"
$path_line
USERENVEOF

    if [ "$DEPLOY_USER" != "root" ]; then
        chown "$DEPLOY_USER:$DEPLOY_USER" "$profile_file"
    fi
    echo "  $key=$value -> $profile_file"
}}

# 查找 JAVA_HOME (按优先级: 环境变量 > /etc/profile > /etc/profile.d/ > ~/.bashrc > readlink)
find_java_home() {{
    if [ -n "${{JAVA_HOME:-}}" ]; then return 0; fi

    # 1. /etc/profile (新方式: write_user_env 写入此处)
    if [ -f /etc/profile ] && grep -q "JAVA_HOME=" /etc/profile 2>/dev/null; then
        JAVA_HOME=$(grep "^export JAVA_HOME=" /etc/profile | head -1 | cut -d'"' -f2)
        export JAVA_HOME
    fi
    if [ -n "${{JAVA_HOME:-}}" ]; then return 0; fi

    # 2. /etc/profile.d/ (兼容旧方式)
    for f in /etc/profile.d/*.sh; do
        if [ -f "$f" ] && grep -q "JAVA_HOME=" "$f" 2>/dev/null; then
            source "$f"; break
        fi
    done
    if [ -n "${{JAVA_HOME:-}}" ]; then return 0; fi

    # 3. 部署用户的 ~/.bashrc
    local user_bashrc
    if [ "$DEPLOY_USER" = "root" ]; then
        user_bashrc="/root/.bashrc"
    else
        user_bashrc="$(eval echo "~$DEPLOY_USER")/.bashrc"
    fi
    if [ -f "$user_bashrc" ] && grep -q "JAVA_HOME=" "$user_bashrc" 2>/dev/null; then
        JAVA_HOME=$(grep "^export JAVA_HOME=" "$user_bashrc" | head -1 | cut -d'"' -f2)
        export JAVA_HOME
    fi
    if [ -n "${{JAVA_HOME:-}}" ]; then return 0; fi

    # 4. readlink fallback
    if command -v java &>/dev/null; then
        local java_path
        java_path=$(readlink -f "$(which java)" 2>/dev/null || true)
        if [ -n "$java_path" ]; then
            JAVA_HOME="${{java_path%/bin/java}}"
            export JAVA_HOME
        fi
    fi
}}

# 查找 HADOOP_HOME (同上优先级)
find_hadoop_home() {{
    if [ -n "${{HADOOP_HOME:-}}" ]; then return 0; fi

    # 1. /etc/profile
    if [ -f /etc/profile ] && grep -q "HADOOP_HOME=" /etc/profile 2>/dev/null; then
        HADOOP_HOME=$(grep "^export HADOOP_HOME=" /etc/profile | head -1 | cut -d'"' -f2)
        export HADOOP_HOME
    fi
    if [ -n "${{HADOOP_HOME:-}}" ]; then return 0; fi

    # 2. /etc/profile.d/ (兼容旧方式)
    for f in /etc/profile.d/*.sh; do
        if [ -f "$f" ] && grep -q "HADOOP_HOME=" "$f" 2>/dev/null; then
            source "$f"; break
        fi
    done
    if [ -n "${{HADOOP_HOME:-}}" ]; then return 0; fi

    # 3. ~/.bashrc
    local user_bashrc
    if [ "$DEPLOY_USER" = "root" ]; then
        user_bashrc="/root/.bashrc"
    else
        user_bashrc="$(eval echo "~$DEPLOY_USER")/.bashrc"
    fi
    if [ -f "$user_bashrc" ] && grep -q "HADOOP_HOME=" "$user_bashrc" 2>/dev/null; then
        HADOOP_HOME=$(grep "^export HADOOP_HOME=" "$user_bashrc" | head -1 | cut -d'"' -f2)
        export HADOOP_HOME
    fi
}}
'''


def download_function() -> str:
    """
    根据用户配置生成下载函数的 bash 代码
    用户在前端选择首选下载器后，脚本优先使用该工具
    如果系统没装且开启了自动安装，则尝试安装
    """
    config = _load_config()
    preferred = config.get("preferred", "aria2c")
    auto_install = config.get("auto_install", True)

    # 根据用户选择构建下载逻辑
    return f'''
# ========== 下载工具配置 ==========
# 用户选择的下载器: {preferred}
# 自动安装: {"是" if auto_install else "否"}

_install_tool() {{
    local tool="$1"
    echo "  安装 $tool..."
    if command -v apt-get &>/dev/null; then
        apt-get install -y -qq "$tool" 2>/dev/null && return 0
    elif command -v yum &>/dev/null; then
        yum install -y -q "$tool" 2>/dev/null && return 0
    elif command -v dnf &>/dev/null; then
        dnf install -y -q "$tool" 2>/dev/null && return 0
    fi
    return 1
}}

# fast_download URL DEST_FILE
fast_download() {{
    local url="$1"
    local dest="$2"
    local dest_dir
    dest_dir="$(dirname "$dest")"
    local dest_name
    dest_name="$(basename "$dest")"

{_gen_preferred_block(preferred, auto_install)}

{_gen_fallback_blocks(preferred)}

    echo "  错误: 所有下载方式均失败" >&2
    return 1
}}
'''


def _gen_preferred_block(preferred: str, auto_install: bool) -> str:
    """生成首选下载器的 bash 代码"""
    check_and_run = _tool_run_block(preferred)

    if auto_install:
        return f'''    # 首选: {preferred}
    if command -v {preferred} &>/dev/null; then
{check_and_run}
    else
        echo "  {preferred} 未安装，正在自动安装..."
        if _install_tool "{_tool_pkg_name(preferred)}"; then
{check_and_run}
        else
            echo "  {preferred} 安装失败，尝试备选工具..."
        fi
    fi'''
    else:
        return f'''    # 首选: {preferred}
    if command -v {preferred} &>/dev/null; then
{check_and_run}
    fi'''


def _gen_fallback_blocks(preferred: str) -> str:
    """生成备选下载器的 bash 代码 (排除首选)"""
    fallbacks = ["aria2c", "axel", "wget", "curl"]
    fallbacks = [t for t in fallbacks if t != preferred]

    blocks = []
    for tool in fallbacks:
        run_block = _tool_run_block(tool)
        blocks.append(f'''    # 备选: {tool}
    if command -v {tool} &>/dev/null; then
{run_block}
    fi''')

    return "\n\n".join(blocks)


def _tool_run_block(tool: str) -> str:
    """生成单个下载工具的执行代码 (缩进 8 空格)

    注意: Agent 以非交互方式执行脚本 (非 TTY)，因此:
    - 不能依赖 \\r 覆盖式进度条 (grep / read 无法逐行捕获)
    - 必须使用日志模式输出, 每行以 \\n 结尾
    - 避免管道 grep 过滤, 否则非 TTY 下格式不同导致全部被丢弃
    """
    if tool == "aria2c":
        # --show-console-readout=false  禁用交互式 \\r 进度条
        # --summary-interval=3          每 3 秒输出一次下载摘要 (带 \\n)
        # --human-readable=true         显示可读的速度/大小
        # 不加管道, 让日志直接输出给 Agent 捕获
        return '''        echo "  使用 aria2c 下载 (16线程并行)..."
        aria2c -x 16 -s 16 -k 1M --max-tries=3 --retry-wait=2 \\
            --console-log-level=notice --summary-interval=3 \\
            --show-console-readout=false --human-readable=true \\
            -d "$dest_dir" -o "$dest_name" "$url"
        [ -f "$dest" ] && return 0'''
    elif tool == "axel":
        # axel -a 的进度条也是 \\r 覆盖, 非 TTY 无法捕获
        # 去掉 -a 和 tail, 直接输出
        return '''        echo "  使用 axel 下载 (8线程并行)..."
        axel -n 8 -o "$dest" "$url" 2>&1
        [ -f "$dest" ] && return 0'''
    elif tool == "wget":
        # --progress=dot:mega  非 TTY 下每 1MB 打一个点, 兼容性好
        return '''        echo "  使用 wget 下载..."
        wget --progress=dot:mega -O "$dest" "$url" 2>&1
        [ -f "$dest" ] && return 0'''
    elif tool == "curl":
        # 非 TTY 下 --progress-bar 无效, 改用默认 # 进度
        return '''        echo "  使用 curl 下载..."
        curl -L -# -o "$dest" "$url" 2>&1
        [ -f "$dest" ] && return 0'''
    return ""


def _tool_pkg_name(tool: str) -> str:
    """下载工具对应的包名"""
    return {"aria2c": "aria2", "axel": "axel", "wget": "wget", "curl": "curl"}.get(tool, tool)
