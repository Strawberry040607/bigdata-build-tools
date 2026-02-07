"""
集群环境初始化脚本生成器
在安装任何大数据组件之前，需要完成以下基础配置:
- /etc/hosts: 配置主机名→IP映射
- /etc/hostname: 设置主机名
- SSH 免密登录: 在所有节点间配置无密码SSH
- 关闭防火墙: 停止并禁用 firewalld/ufw
- 关闭 SELinux: 设置为 disabled
"""
from app.services.scripts.common import get_deploy_user


def generate_env_init_script(
    hostname_to_set: str,
    hosts_entries: list[dict],
    configure_hosts_file: bool = True,
    configure_hostname: bool = True,
    configure_ssh_keys: bool = True,
    disable_firewall: bool = True,
    disable_selinux: bool = True,
    ssh_private_key: str = "",
    ssh_public_key: str = "",
) -> str:
    """
    生成环境初始化 bash 脚本 (每个节点一份，hostname 不同)

    Args:
        hostname_to_set: 本节点要设置的主机名
        hosts_entries: [{ip, hostname}] 所有节点的 IP-主机名映射
        configure_hosts_file: 是否配置 /etc/hosts
        configure_hostname: 是否设置主机名
        configure_ssh_keys: 是否配置 SSH 免密
        disable_firewall: 是否关闭防火墙
        disable_selinux: 是否关闭 SELinux
        ssh_private_key: SSH 私钥 (所有节点共享)
        ssh_public_key: SSH 公钥
    """
    deploy_user = get_deploy_user()

    # 计算总步骤数
    steps = []
    if configure_hostname:
        steps.append("hostname")
    if configure_hosts_file:
        steps.append("hosts")
    if configure_ssh_keys:
        steps.append("ssh")
    if disable_firewall:
        steps.append("firewall")
    if disable_selinux:
        steps.append("selinux")
    total = len(steps) if steps else 1

    # 构建 /etc/hosts 条目
    hosts_block = "\n".join(f"{e['ip']}  {e['hostname']}" for e in hosts_entries)

    # SSH 目录
    if deploy_user == "root":
        ssh_dir = "/root/.ssh"
    else:
        ssh_dir = f"/home/{deploy_user}/.ssh"

    sections = []
    step_idx = 0

    # ===== hostname =====
    if configure_hostname:
        step_idx += 1
        pct = int(step_idx / total * 90) + 5
        sections.append(f'''
# ========== [{step_idx}/{total}] 设置主机名 ==========
echo "[PROGRESS:{max(5, pct - 15)}] [步骤 {step_idx}/{total}] 设置主机名..."
hostnamectl set-hostname "{hostname_to_set}" 2>/dev/null || \\
    echo "{hostname_to_set}" > /etc/hostname
echo "  主机名已设置为: {hostname_to_set}"
echo "[PROGRESS:{pct}] [步骤 {step_idx}/{total}] 主机名设置完成"
''')

    # ===== /etc/hosts =====
    if configure_hosts_file:
        step_idx += 1
        pct = int(step_idx / total * 90) + 5
        sections.append(f'''
# ========== [{step_idx}/{total}] 配置 /etc/hosts ==========
echo "[PROGRESS:{max(5, pct - 15)}] [步骤 {step_idx}/{total}] 配置 /etc/hosts..."
cp /etc/hosts /etc/hosts.bak.$(date +%s) 2>/dev/null || true
# 清除旧的集群条目
sed -i '/# Cluster-Deployer-BEGIN/,/# Cluster-Deployer-END/d' /etc/hosts
# 追加新条目
cat >> /etc/hosts << 'HOSTSENTRYEOF'
# Cluster-Deployer-BEGIN
{hosts_block}
# Cluster-Deployer-END
HOSTSENTRYEOF
echo "  /etc/hosts 已更新 ({len(hosts_entries)} 条记录)"
echo "[PROGRESS:{pct}] [步骤 {step_idx}/{total}] /etc/hosts 配置完成"
''')

    # ===== SSH 免密 =====
    if configure_ssh_keys and ssh_private_key and ssh_public_key:
        step_idx += 1
        pct = int(step_idx / total * 90) + 5
        # 对用户配置
        owner_cmd = ""
        if deploy_user != "root":
            owner_cmd = f'''
# 确保部署用户存在
if ! id "{deploy_user}" &>/dev/null; then
    useradd -m -s /bin/bash "{deploy_user}"
fi
chown -R "{deploy_user}:{deploy_user}" "{ssh_dir}"
'''
        sections.append(f'''
# ========== [{step_idx}/{total}] 配置 SSH 免密登录 ==========
echo "[PROGRESS:{max(5, pct - 15)}] [步骤 {step_idx}/{total}] 配置 SSH 免密登录..."
SSH_DIR="{ssh_dir}"
mkdir -p "$SSH_DIR"
chmod 700 "$SSH_DIR"

# 写入共享密钥对
cat > "$SSH_DIR/id_rsa" << 'PRIVKEYEOF'
{ssh_private_key}
PRIVKEYEOF
chmod 600 "$SSH_DIR/id_rsa"

cat > "$SSH_DIR/id_rsa.pub" << 'PUBKEYEOF'
{ssh_public_key}
PUBKEYEOF
chmod 644 "$SSH_DIR/id_rsa.pub"

# 添加到 authorized_keys (去重)
PUBKEY=$(cat "$SSH_DIR/id_rsa.pub")
touch "$SSH_DIR/authorized_keys"
grep -qF "$PUBKEY" "$SSH_DIR/authorized_keys" 2>/dev/null || echo "$PUBKEY" >> "$SSH_DIR/authorized_keys"
chmod 600 "$SSH_DIR/authorized_keys"

# 配置 SSH 客户端 (集群内免确认)
cat > "$SSH_DIR/config" << 'SSHCONFEOF'
Host *
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    LogLevel ERROR
SSHCONFEOF
chmod 600 "$SSH_DIR/config"
{owner_cmd}
echo "  SSH 免密登录已配置 (用户: {deploy_user})"
echo "[PROGRESS:{pct}] [步骤 {step_idx}/{total}] SSH 免密配置完成"
''')

    # ===== 防火墙 =====
    if disable_firewall:
        step_idx += 1
        pct = int(step_idx / total * 90) + 5
        sections.append(f'''
# ========== [{step_idx}/{total}] 关闭防火墙 ==========
echo "[PROGRESS:{max(5, pct - 15)}] [步骤 {step_idx}/{total}] 关闭防火墙..."
if command -v firewall-cmd &>/dev/null; then
    systemctl stop firewalld 2>/dev/null || true
    systemctl disable firewalld 2>/dev/null || true
    echo "  firewalld 已停止并禁用"
elif command -v ufw &>/dev/null; then
    ufw disable 2>/dev/null || true
    echo "  ufw 已关闭"
elif command -v iptables &>/dev/null; then
    iptables -F 2>/dev/null || true
    iptables -X 2>/dev/null || true
    echo "  iptables 规则已清空"
else
    echo "  未检测到防火墙服务，跳过"
fi
echo "[PROGRESS:{pct}] [步骤 {step_idx}/{total}] 防火墙已关闭"
''')

    # ===== SELinux =====
    if disable_selinux:
        step_idx += 1
        pct = int(step_idx / total * 90) + 5
        sections.append(f'''
# ========== [{step_idx}/{total}] 关闭 SELinux ==========
echo "[PROGRESS:{max(5, pct - 15)}] [步骤 {step_idx}/{total}] 关闭 SELinux..."
if [ -f /etc/selinux/config ]; then
    sed -i 's/^SELINUX=enforcing/SELINUX=disabled/' /etc/selinux/config
    sed -i 's/^SELINUX=permissive/SELINUX=disabled/' /etc/selinux/config
    setenforce 0 2>/dev/null || true
    echo "  SELinux 已设置为 disabled (重启后永久生效)"
else
    echo "  未检测到 SELinux，跳过"
fi
echo "[PROGRESS:{pct}] [步骤 {step_idx}/{total}] SELinux 已关闭"
''')

    body = "\n".join(sections)

    return f'''#!/bin/bash
# 集群环境初始化脚本 - 由 Cluster Deployer 自动生成
# 目标主机: {hostname_to_set}
set -euo pipefail

echo "[PROGRESS:2] 开始环境初始化 ({total} 个配置项)..."
echo "  目标主机名: {hostname_to_set}"
echo "  部署用户: {deploy_user}"
{body}
echo "[PROGRESS:100] [完成] 环境初始化成功"
echo "  已完成: {", ".join(steps)}"
echo "[STATUS:success]"
'''
