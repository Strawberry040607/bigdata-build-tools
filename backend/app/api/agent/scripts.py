"""
Agent Script Generation
- install.sh: Single curl command installs/upgrades everything
"""

AGENT_VERSION = "2.0.0"


def generate_install_script() -> str:
    """Generate the all-in-one agent installation script"""
    return r'''#!/bin/bash
#
# Cluster Deployer Agent - 一键安装/升级脚本
# curl -sSL http://server:8000/api/agent/install.sh | sudo bash -s -- <SERVER_IP>
#

set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
log_info()  { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# ========== 参数检查 ==========
if [ "$EUID" -ne 0 ]; then log_error "请使用 root 权限运行"; exit 1; fi

SERVER_ARG="${1:-}"
if [ -z "$SERVER_ARG" ]; then
    log_error "用法: curl -sSL http://<IP>:8000/api/agent/install.sh | sudo bash -s -- <SERVER_IP>"
    exit 1
fi

if [[ "$SERVER_ARG" =~ ^https?:// ]]; then SERVER_URL="$SERVER_ARG"
else SERVER_URL="http://$SERVER_ARG:8000"; fi

INSTALL_DIR="/opt/cluster-agent"
BINARY="$INSTALL_DIR/cluster-agent"
SERVICE_NAME="cluster-agent"

log_info "========================================="
log_info "  Cluster Agent 安装程序 v2.0"
log_info "  服务器: $SERVER_URL"
log_info "========================================="

# ========== 1. 停止旧服务/进程 ==========
log_info "[1/5] 停止旧服务..."
# 清理旧版 systemd 服务 (如果存在)
if systemctl is-active --quiet $SERVICE_NAME 2>/dev/null; then
    systemctl stop $SERVICE_NAME
fi
systemctl disable $SERVICE_NAME 2>/dev/null || true
rm -f /etc/systemd/system/$SERVICE_NAME.service
systemctl daemon-reload 2>/dev/null || true
# 杀掉所有残留进程
killall -9 cluster-agent 2>/dev/null || true
killall -9 agent.sh 2>/dev/null || true
# 清理旧版 Agent 残留文件
rm -f /opt/agent-linux-amd64 /opt/agent.json /opt/1.sh 2>/dev/null || true
rm -rf /opt/software 2>/dev/null || true
log_info "  旧服务/进程已清理"

# ========== 2. 下载二进制 ==========
log_info "[2/5] 下载 Agent 二进制..."
mkdir -p "$INSTALL_DIR"

# 删除旧文件
rm -f "$BINARY" "$INSTALL_DIR/agent.sh"

# 检测架构
ARCH=$(uname -m)
log_info "  系统架构: $ARCH"

if ! curl -sSL -f -o "$BINARY" "$SERVER_URL/api/agent/download?arch=$ARCH"; then
    log_error "下载失败! 请检查:"
    log_error "  1. 服务器地址是否正确: $SERVER_URL"
    log_error "  2. 是否已编译 Agent: cd agent && make build-linux"
    exit 1
fi
chmod +x "$BINARY"
FILE_SIZE=$(stat -c%s "$BINARY" 2>/dev/null || echo 0)
log_info "  下载完成 ($(($FILE_SIZE / 1024 / 1024))MB)"

# ========== 3. 写入配置 ==========
log_info "[3/5] 写入配置..."
cat > "$INSTALL_DIR/config.env" << EOF
SERVER_URL=$SERVER_URL
AGENT_VERSION=2.0.0
EOF

# ========== 4. 注册 Agent ==========
log_info "[4/5] 注册 Agent..."

# 保留旧 token（如果升级的话）
if [ -f "$INSTALL_DIR/.agent_token" ]; then
    log_info "  发现已有 Token，跳过注册（升级模式）"
else
    # 启动 agent 执行注册，等待 token 生成
    "$BINARY" --server "$SERVER_URL" > /tmp/cluster-agent-reg.log 2>&1 &
    REG_PID=$!

    for i in $(seq 1 15); do
        if [ -f "$INSTALL_DIR/.agent_token" ]; then break; fi
        sleep 1
    done

    kill $REG_PID 2>/dev/null || true
    wait $REG_PID 2>/dev/null || true

    if [ ! -f "$INSTALL_DIR/.agent_token" ]; then
        log_error "注册失败! 日志:"
        cat /tmp/cluster-agent-reg.log 2>/dev/null || true
        exit 1
    fi
    log_info "  注册成功!"
fi

# ========== 5. 启动 Agent (nohup 后台进程) ==========
log_info "[5/5] 启动 Agent..."

nohup "$BINARY" &>/var/log/cluster-agent.log &
AGENT_PID=$!

# 等待进程稳定
sleep 2
if kill -0 $AGENT_PID 2>/dev/null; then
    log_info "========================================="
    log_info "  安装成功! (PID: $AGENT_PID)"
    log_info "  日志: tail -f /var/log/cluster-agent.log"
    log_info "  停止: pkill -x cluster-agent"
    log_info "========================================="
else
    log_error "启动失败! 查看日志:"
    cat /var/log/cluster-agent.log 2>/dev/null | tail -20
    exit 1
fi
'''
