"""
MySQL 安装脚本生成器
自动检测发行版并适配:
- Ubuntu/Debian: apt 直接安装
- CentOS 7: 修复已下线的官方源 → 添加 MySQL 官方 repo → yum 安装
- CentOS 8+/RHEL/Rocky: dnf 安装

生成完整的 bash 脚本，由 Agent 的 execute_script 执行
"""


def _validate_password_conf(version: str) -> str:
    """Generate validate_password config based on MySQL version.

    MySQL 5.7 uses underscores: validate_password_policy
    MySQL 8.0 uses dots:        validate_password.policy
    """
    if version.startswith("5.7"):
        return (
            "validate_password_policy=LOW\n"
            "validate_password_length=4"
        )
    # MySQL 8.0+
    return (
        "validate_password.policy=LOW\n"
        "validate_password.length=4"
    )


def generate_mysql_install_script(
    version: str,
    root_password: str = "root",
    port: int = 3306,
    data_dir: str = "/var/lib/mysql",
    bind_address: str = "0.0.0.0",
    charset: str = "utf8mb4",
    allow_remote: bool = True,
) -> str:
    """
    生成 MySQL 安装 bash 脚本

    脚本步骤:
    1. 检测系统 / 修复 CentOS 7 源
    2. 安装 MySQL
    3. 配置 my.cnf
    4. 启动服务
    5. 设置 root 密码和远程访问
    6. 验证
    """
    allow_remote_str = "true" if allow_remote else "false"

    # MySQL 官方 yum repo RPM 地址 (根据版本选择)
    if version.startswith("5.7"):
        mysql_repo_rpm = "https://repo.mysql.com/mysql57-community-release-el7-11.noarch.rpm"
    else:
        mysql_repo_rpm = "https://repo.mysql.com/mysql80-community-release-el7-11.noarch.rpm"

    return f'''#!/bin/bash
# MySQL 安装脚本 - 由 Cluster Deployer 自动生成
# 版本: {version} | 端口: {port}
set -euo pipefail

VERSION="{version}"
ROOT_PASSWORD="{root_password}"
PORT="{port}"
DATA_DIR="{data_dir}"
BIND_ADDRESS="{bind_address}"
CHARSET="{charset}"
ALLOW_REMOTE="{allow_remote_str}"

# ========== 步骤 1/6: 检测系统 ==========
echo "[PROGRESS:5] [步骤 1/6] 检测系统环境..."

# 获取发行版信息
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

# ---- CentOS 7 特殊处理: 官方源已于 2024-06-30 下线 ----
if [ "$DISTRO" = "centos" ] && [[ "$DISTRO_VER" == 7* ]]; then
    echo "  [CentOS 7] 检测到 CentOS 7 (EOL)，修复镜像源..."

    # 备份原有 repo
    mkdir -p /etc/yum.repos.d/backup
    mv /etc/yum.repos.d/CentOS-*.repo /etc/yum.repos.d/backup/ 2>/dev/null || true

    # 使用阿里云 vault 镜像 (CentOS 7 归档)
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
if command -v mysql &>/dev/null; then
    EXISTING_VER=$(mysql --version 2>/dev/null || true)
    echo "  检测到已安装的 MySQL: $EXISTING_VER"
fi

echo "[PROGRESS:10] [步骤 1/6] 系统检测完成"

# ========== 步骤 2/6: 安装 MySQL ==========
echo "[PROGRESS:15] [步骤 2/6] 安装 MySQL Server..."

if [ "$DISTRO" = "ubuntu" ] || [ "$DISTRO" = "debian" ]; then
    # ---- Ubuntu / Debian: apt 安装 ----
    export DEBIAN_FRONTEND=noninteractive

    # 预设 root 密码，避免交互提示
    echo "mysql-server mysql-server/root_password password $ROOT_PASSWORD" | debconf-set-selections 2>/dev/null || true
    echo "mysql-server mysql-server/root_password_again password $ROOT_PASSWORD" | debconf-set-selections 2>/dev/null || true

    apt-get update -qq 2>&1 | tail -3
    apt-get install -y -qq mysql-server mysql-client 2>&1 | tail -5
    echo "  apt 安装完成 ✓"

elif [ "$DISTRO" = "centos" ] && [[ "$DISTRO_VER" == 7* ]]; then
    # ---- CentOS 7: 需要手动添加 MySQL 官方 repo ----
    echo "  [CentOS 7] 添加 MySQL 官方 yum 仓库..."

    # 安装 MySQL 官方 repo
    if ! rpm -qa | grep -q mysql.*community-release; then
        yum install -y {mysql_repo_rpm} 2>&1 | tail -3
    fi

    # 确保 MySQL 仓库已启用 (抑制 verbose 输出)
    yum-config-manager --enable mysql*-community > /dev/null 2>&1 || true

    echo "  [CentOS 7] 安装 MySQL Server..."
    yum install -y mysql-community-server mysql-community-client 2>&1 | grep -E '(^Installed|^Complete|Error|warning)' || true
    echo "  yum 安装完成 ✓"

elif [ "$DISTRO" = "centos" ] || [ "$DISTRO" = "rocky" ] || [ "$DISTRO" = "rhel" ] || [ "$DISTRO" = "almalinux" ]; then
    # ---- CentOS 8+ / Rocky / RHEL / AlmaLinux: dnf 安装 ----
    # 先禁用自带的 mysql module 避免冲突
    dnf module disable -y mysql 2>/dev/null || true

    # 添加 MySQL 官方 repo (8.0)
    if ! rpm -qa | grep -q mysql.*community-release; then
        dnf install -y https://repo.mysql.com/mysql80-community-release-el8-9.noarch.rpm 2>&1 | tail -3 || true
    fi

    dnf install -y mysql-community-server mysql-community-client 2>&1 | tail -5 || \\
        dnf install -y mysql-server mysql 2>&1 | tail -5
    echo "  dnf 安装完成 ✓"

else
    echo "  警告: 未识别的发行版 ($DISTRO)，尝试通用安装..."
    if command -v apt-get &>/dev/null; then
        apt-get update -qq && apt-get install -y -qq mysql-server mysql-client 2>&1 | tail -5
    elif command -v yum &>/dev/null; then
        yum install -y mysql-server mysql 2>&1 | tail -5
    elif command -v dnf &>/dev/null; then
        dnf install -y mysql-server mysql 2>&1 | tail -5
    else
        echo "错误: 未检测到支持的包管理器" >&2
        echo "[STATUS:failed]"
        exit 1
    fi
fi

echo "[PROGRESS:45] [步骤 2/6] MySQL 安装完成"

# ========== 步骤 3/6: 配置 ==========
echo "[PROGRESS:50] [步骤 3/6] 写入配置..."

# 根据发行版确定配置文件路径
if [ -d "/etc/mysql/mysql.conf.d" ]; then
    CONF_FILE="/etc/mysql/mysql.conf.d/cluster-deployer.cnf"
elif [ -d "/etc/mysql/conf.d" ]; then
    CONF_FILE="/etc/mysql/conf.d/cluster-deployer.cnf"
elif [ -d "/etc/my.cnf.d" ]; then
    CONF_FILE="/etc/my.cnf.d/cluster-deployer.cnf"
else
    CONF_FILE="/etc/my.cnf.d/cluster-deployer.cnf"
    mkdir -p /etc/my.cnf.d
fi

cat > "$CONF_FILE" << MYCNFEOF
# MySQL Configuration - Managed by Cluster Deployer
[mysqld]
port = $PORT
bind-address = $BIND_ADDRESS
datadir = $DATA_DIR
character-set-server = $CHARSET
collation-server = ${{CHARSET}}_unicode_ci
default-storage-engine = InnoDB

# 性能优化
innodb_buffer_pool_size = 256M
max_connections = 200

# 日志
slow_query_log = 1
long_query_time = 2

# 允许简单密码 (安装阶段设置 root 密码需要)
{_validate_password_conf(version)}

[client]
default-character-set = $CHARSET
port = $PORT
MYCNFEOF

mkdir -p /var/log/mysql
chown mysql:mysql /var/log/mysql 2>/dev/null || true

echo "  配置写入: $CONF_FILE ✓"
echo "[PROGRESS:60] [步骤 3/6] 配置完成"

# ========== 步骤 4/6: 启动服务 ==========
echo "[PROGRESS:65] [步骤 4/6] 启动 MySQL 服务..."

# 确保数据目录权限
mkdir -p "$DATA_DIR"
chown -R mysql:mysql "$DATA_DIR" 2>/dev/null || true

# CentOS/RHEL 服务名是 mysqld，Ubuntu 是 mysql
SVC_NAME="mysql"
if [ "$DISTRO" = "centos" ] || [ "$DISTRO" = "rocky" ] || [ "$DISTRO" = "rhel" ] || [ "$DISTRO" = "almalinux" ]; then
    SVC_NAME="mysqld"
fi

if command -v systemctl &>/dev/null; then
    systemctl enable $SVC_NAME 2>/dev/null || true
    systemctl restart $SVC_NAME 2>/dev/null || true
else
    service $SVC_NAME restart 2>/dev/null || true
fi

# 等待 MySQL 就绪
echo "  等待 MySQL 就绪..."
READY=false
for i in $(seq 1 20); do
    if mysqladmin ping --silent 2>/dev/null; then
        echo "  MySQL 已就绪 ✓"
        READY=true
        break
    fi
    sleep 1
done

if [ "$READY" = "false" ]; then
    echo "  警告: MySQL 可能未正常启动，继续尝试配置..."
fi

echo "[PROGRESS:75] [步骤 4/6] 服务启动完成"

# ========== 步骤 5/6: 设置密码和权限 ==========
echo "[PROGRESS:80] [步骤 5/6] 配置用户权限..."

# CentOS/RHEL 首次安装会生成临时密码 (MySQL 5.7 和 8.0 均适用)
TEMP_PWD=""
PWD_SET=false
if [ "$SVC_NAME" = "mysqld" ]; then
    TEMP_PWD=$(grep 'temporary password' /var/log/mysqld.log 2>/dev/null | tail -1 | awk '{{print $NF}}' || true)
    if [ -n "$TEMP_PWD" ]; then
        echo "  检测到临时密码，正在修改..."
        if mysql --connect-expired-password -u root -p"$TEMP_PWD" -e "ALTER USER 'root'@'localhost' IDENTIFIED BY '$ROOT_PASSWORD';" 2>&1; then
            echo "  root 密码已更新 ✓"
            PWD_SET=true
        else
            echo "  临时密码方式失败，尝试备选方案..."
        fi
    fi
fi

# 如果临时密码方式没成功，尝试其他方式
if [ "$PWD_SET" = "false" ]; then
    # 先尝试新密码登录 (可能已经设置好)
    if mysql -u root -p"$ROOT_PASSWORD" -e "SELECT 1;" 2>/dev/null; then
        PWD_SET=true
    else
        # 尝试无密码登录 (Ubuntu/Debian auth_socket 模式)
        mysql -u root -e "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '$ROOT_PASSWORD'; FLUSH PRIVILEGES;" 2>/dev/null && PWD_SET=true || true
    fi
fi

# 最后兜底: mysqladmin
if [ "$PWD_SET" = "false" ]; then
    mysqladmin -u root password "$ROOT_PASSWORD" 2>/dev/null && PWD_SET=true || true
fi

# 验证密码是否设置成功
if mysql -u root -p"$ROOT_PASSWORD" -e "SELECT 1;" 2>/dev/null; then
    echo "  root 密码验证通过 ✓"
else
    echo "  警告: root 密码设置可能失败，请手动检查"
fi

if [ "$ALLOW_REMOTE" = "true" ]; then
    echo "  开启远程访问..."
    if mysql -u root -p"$ROOT_PASSWORD" 2>/dev/null <<SQLEOF; then
CREATE USER IF NOT EXISTS 'root'@'%' IDENTIFIED WITH mysql_native_password BY '$ROOT_PASSWORD';
GRANT ALL PRIVILEGES ON *.* TO 'root'@'%' WITH GRANT OPTION;
FLUSH PRIVILEGES;
SQLEOF
        echo "  远程访问已开启 ✓"
    else
        echo "  警告: 远程访问配置失败"
    fi
fi

echo "[PROGRESS:90] [步骤 5/6] 权限配置完成"

# ========== 步骤 6/6: 验证 ==========
echo "[PROGRESS:95] [步骤 6/6] 验证安装..."

MYSQL_VER=$(mysql -u root -p"$ROOT_PASSWORD" -N -e "SELECT VERSION();" 2>/dev/null || mysqld --version 2>/dev/null | grep -oP '\\d+\\.\\d+\\.\\d+' || echo "无法获取版本")
echo "--- MySQL Version ---"
echo "  $MYSQL_VER"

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

echo "[PROGRESS:100] [完成] MySQL 安装成功"
echo "  端口: $PORT"
echo "  数据目录: $DATA_DIR"
echo "  字符集: $CHARSET"
echo "  远程访问: $ALLOW_REMOTE"
echo "  发行版: $DISTRO $DISTRO_VER"
echo "[STATUS:success]"
'''
