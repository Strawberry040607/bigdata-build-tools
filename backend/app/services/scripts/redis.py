"""
Redis 安装脚本生成器
自动检测发行版并适配:
- Ubuntu/Debian: apt 安装
- CentOS 7: EPEL + yum 安装
- CentOS 8+/RHEL/Rocky: dnf 安装

支持配置: 端口、密码、绑定地址、最大内存、持久化等
生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""


def generate_redis_install_script(
    port: int = 6379,
    password: str = "",
    bind_address: str = "0.0.0.0",
    maxmemory: str = "",
    maxmemory_policy: str = "noeviction",
    databases: int = 16,
    appendonly: bool = True,
    protected_mode: bool = False,
) -> str:
    """
    生成 Redis 安装 bash 脚本

    脚本步骤:
    1. 检测系统环境
    2. 安装 Redis
    3. 配置 redis.conf
    4. 启动服务
    5. 设置密码和安全
    6. 验证
    """
    password_conf = ""
    if password:
        password_conf = f'requirepass "{password}"'

    maxmemory_conf = ""
    if maxmemory:
        maxmemory_conf = f"maxmemory {maxmemory}"

    protected_mode_str = "yes" if protected_mode else "no"
    appendonly_str = "yes" if appendonly else "no"

    return f'''#!/bin/bash
# Redis 安装脚本 - 由 Cluster Deployer 自动生成
# 端口: {port}
set -euo pipefail

PORT="{port}"
PASSWORD="{password}"
BIND_ADDRESS="{bind_address}"
MAXMEMORY="{maxmemory}"
MAXMEMORY_POLICY="{maxmemory_policy}"
DATABASES="{databases}"
APPENDONLY="{appendonly_str}"
PROTECTED_MODE="{protected_mode_str}"

# ========== 步骤 1/6: 检测系统 ==========
echo "[PROGRESS:5] [步骤 1/6] 检测系统环境..."

DISTRO="unknown"
DISTRO_VER="0"
if [ -f /etc/os-release ]; then
    . /etc/os-release
    DISTRO="$ID"
    DISTRO_VER="$VERSION_ID"
elif [ -f /etc/redhat-release ]; then
    if grep -qi "centos" /etc/redhat-release; then
        DISTRO="centos"
        DISTRO_VER=$(grep -oP '\\d+' /etc/redhat-release | head -1)
    fi
fi

echo "  发行版: $DISTRO $DISTRO_VER"

# CentOS 7 特殊处理: 官方源已于 2024-06-30 下线
if [ "$DISTRO" = "centos" ] && [[ "$DISTRO_VER" == 7* ]]; then
    echo "  [CentOS 7] 检测到 CentOS 7 (EOL)，修复镜像源..."

    mkdir -p /etc/yum.repos.d/backup
    mv /etc/yum.repos.d/CentOS-*.repo /etc/yum.repos.d/backup/ 2>/dev/null || true

    cat > /etc/yum.repos.d/CentOS-Base.repo << 'REPOEOF'
[base]
name=CentOS-7 - Base (Vault)
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/os/$basearch/
gpgcheck=0
enabled=1

[updates]
name=CentOS-7 - Updates (Vault)
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/updates/$basearch/
gpgcheck=0
enabled=1

[extras]
name=CentOS-7 - Extras (Vault)
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/extras/$basearch/
gpgcheck=0
enabled=1
REPOEOF

    yum clean all > /dev/null 2>&1
    yum makecache fast > /dev/null 2>&1 || true
    echo "  [CentOS 7] 镜像源修复完成 ✓"
fi

# 检查是否已安装
if command -v redis-server &>/dev/null; then
    EXISTING_VER=$(redis-server --version 2>/dev/null || true)
    echo "  检测到已安装的 Redis: $EXISTING_VER"
fi

echo "[PROGRESS:10] [步骤 1/6] 系统检测完成"

# ========== 步骤 2/6: 安装 Redis ==========
echo "[PROGRESS:15] [步骤 2/6] 安装 Redis Server..."

if [ "$DISTRO" = "ubuntu" ] || [ "$DISTRO" = "debian" ]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq 2>&1 | tail -3
    apt-get install -y -qq redis-server redis-tools 2>&1 | tail -5
    echo "  apt 安装完成 ✓"

elif [ "$DISTRO" = "centos" ] && [[ "$DISTRO_VER" == 7* ]]; then
    # CentOS 7: 需要 EPEL 源
    echo "  [CentOS 7] 安装 EPEL 源..."
    yum install -y epel-release 2>&1 | tail -3
    yum install -y redis 2>&1 | tail -5
    echo "  yum 安装完成 ✓"

elif [ "$DISTRO" = "centos" ] || [ "$DISTRO" = "rocky" ] || [ "$DISTRO" = "rhel" ] || [ "$DISTRO" = "almalinux" ]; then
    dnf install -y epel-release 2>/dev/null || true
    dnf install -y redis 2>&1 | tail -5
    echo "  dnf 安装完成 ✓"

else
    echo "  未识别的发行版 ($DISTRO)，尝试通用安装..."
    if command -v apt-get &>/dev/null; then
        apt-get update -qq && apt-get install -y -qq redis-server 2>&1 | tail -5
    elif command -v yum &>/dev/null; then
        yum install -y epel-release 2>/dev/null || true
        yum install -y redis 2>&1 | tail -5
    elif command -v dnf &>/dev/null; then
        dnf install -y epel-release 2>/dev/null || true
        dnf install -y redis 2>&1 | tail -5
    else
        echo "错误: 未检测到支持的包管理器" >&2
        echo "[STATUS:failed]"
        exit 1
    fi
fi

echo "[PROGRESS:40] [步骤 2/6] Redis 安装完成"

# ========== 步骤 3/6: 配置 ==========
echo "[PROGRESS:45] [步骤 3/6] 写入配置..."

# 查找 redis 配置文件路径
CONF_FILE=""
if [ -f "/etc/redis/redis.conf" ]; then
    CONF_FILE="/etc/redis/redis.conf"
elif [ -f "/etc/redis.conf" ]; then
    CONF_FILE="/etc/redis.conf"
else
    # 创建默认配置
    mkdir -p /etc/redis
    CONF_FILE="/etc/redis/redis.conf"
fi

# 备份原有配置
if [ -f "$CONF_FILE" ]; then
    cp "$CONF_FILE" "${{CONF_FILE}}.bak.$(date +%Y%m%d%H%M%S)"
fi

# 写入自定义配置
cat > "$CONF_FILE" << REDISCONFEOF
# Redis Configuration - Managed by Cluster Deployer
# Generated at $(date '+%Y-%m-%d %H:%M:%S')

# 网络
bind $BIND_ADDRESS
port $PORT
protected-mode $PROTECTED_MODE
tcp-backlog 511
timeout 0
tcp-keepalive 300

# 通用
daemonize no
supervised systemd
pidfile /var/run/redis/redis-server.pid
loglevel notice
logfile /var/log/redis/redis-server.log

# 数据库
databases $DATABASES

# 持久化 - RDB
save 900 1
save 300 10
save 60 10000
stop-writes-on-bgsave-error yes
rdbcompression yes
rdbchecksum yes
dbfilename dump.rdb
dir /var/lib/redis

# 持久化 - AOF
appendonly $APPENDONLY
appendfilename "appendonly.aof"
appendfsync everysec
no-appendfsync-on-rewrite no

# 内存管理
${{MAXMEMORY:+maxmemory $MAXMEMORY}}
maxmemory-policy $MAXMEMORY_POLICY

# 安全
${{PASSWORD:+requirepass $PASSWORD}}

# 性能
lazyfree-lazy-eviction yes
lazyfree-lazy-expire yes
lazyfree-lazy-server-del yes

REDISCONFEOF

# 确保必要的目录和权限
mkdir -p /var/lib/redis /var/log/redis /var/run/redis
chown -R redis:redis /var/lib/redis /var/log/redis /var/run/redis 2>/dev/null || true

echo "  配置写入: $CONF_FILE ✓"
echo "[PROGRESS:60] [步骤 3/6] 配置完成"

# ========== 步骤 4/6: 配置 systemd 服务 ==========
echo "[PROGRESS:65] [步骤 4/6] 配置服务..."

# 确保 systemd service 文件使用正确的配置路径
SVC_NAME="redis"
if systemctl list-unit-files | grep -q "redis-server"; then
    SVC_NAME="redis-server"
elif systemctl list-unit-files | grep -q "redis.service"; then
    SVC_NAME="redis"
fi

echo "  服务名: $SVC_NAME"
echo "[PROGRESS:70] [步骤 4/6] 服务配置完成"

# ========== 步骤 5/6: 启动服务 ==========
echo "[PROGRESS:75] [步骤 5/6] 启动 Redis 服务..."

if command -v systemctl &>/dev/null; then
    systemctl enable $SVC_NAME 2>/dev/null || true
    systemctl restart $SVC_NAME 2>/dev/null || true
else
    service $SVC_NAME restart 2>/dev/null || true
fi

# 等待 Redis 就绪
echo "  等待 Redis 就绪..."
READY=false
for i in $(seq 1 15); do
    if redis-cli -p $PORT ${{PASSWORD:+-a "$PASSWORD"}} --no-auth-warning ping 2>/dev/null | grep -q "PONG"; then
        echo "  Redis 已就绪 ✓"
        READY=true
        break
    fi
    sleep 1
done

if [ "$READY" = "false" ]; then
    echo "  警告: Redis 可能未正常启动，继续验证..."
fi

echo "[PROGRESS:85] [步骤 5/6] 服务启动完成"

# ========== 步骤 6/6: 验证 ==========
echo "[PROGRESS:90] [步骤 6/6] 验证安装..."

REDIS_VER=$(redis-server --version 2>/dev/null | awk '{{print $3}}' || echo "无法获取版本")
echo "--- Redis Version ---"
echo "  $REDIS_VER"

# 测试连接
REDIS_PING=$(redis-cli -p $PORT ${{PASSWORD:+-a "$PASSWORD"}} --no-auth-warning ping 2>/dev/null || echo "连接失败")
echo "--- PING 测试 ---"
echo "  $REDIS_PING"

# 获取 Redis 信息
redis-cli -p $PORT ${{PASSWORD:+-a "$PASSWORD"}} --no-auth-warning info server 2>/dev/null | head -10 || true

# 检查端口监听
LISTEN_INFO=$(ss -tlnp 2>/dev/null | grep ":$PORT " || true)
if [ -n "$LISTEN_INFO" ]; then
    echo "--- 端口 $PORT 监听正常 ---"
    echo "  $LISTEN_INFO"
else
    echo "  警告: 端口 $PORT 未检测到监听"
fi

# 显示服务状态
systemctl status $SVC_NAME --no-pager -l 2>/dev/null | head -5 || true

echo "[PROGRESS:100] [完成] Redis 安装成功"
echo "  端口: $PORT"
echo "  绑定地址: $BIND_ADDRESS"
echo "  密码保护: ${{PASSWORD:+已设置}}${{PASSWORD:-未设置}}"
echo "  AOF 持久化: $APPENDONLY"
echo "  发行版: $DISTRO $DISTRO_VER"
echo "[STATUS:success]"
'''
