# BigData Build Tools

**大数据集群一键部署工具** — 通过 Web 界面可视化管理和部署大数据生态组件到远程 Linux 服务器集群。

## 项目简介

本工具面向大数据运维和开发人员，提供一站式的集群软件生命周期管理，涵盖安装、配置、启停、卸载全流程。无需手动 SSH 登录每台服务器，通过浏览器即可完成所有操作。

## 架构设计

```
┌──────────────┐     HTTP/WS      ┌──────────────┐     WebSocket     ┌──────────────┐
│   Vue 3 前端  │ ◄──────────────► │ FastAPI 后端  │ ◄──────────────► │  Go Agent     │
│   (:3000)    │   Vite 代理 /api  │   (:8000)    │   双向实时通信     │ (远程主机)    │
└──────────────┘                  └──────────────┘                  └──────────────┘
     浏览器                          脚本生成 + 任务调度                  脚本执行 + 状态上报
```

**核心设计理念 — 脚本化执行：**
- 后端生成 Bash 安装/卸载/启停脚本，Agent 只负责执行
- 新增软件支持只需：后端写脚本生成器 + API + 前端页面，**无需修改 Agent**
- Agent 通过心跳自动上报系统指标和已安装软件状态

## 支持的软件 (11种)

| 分类 | 软件 | 部署模式 |
|------|------|----------|
| **基础环境** | JDK | 多版本多发行版 (Oracle/OpenJDK) |
| **基础环境** | Anaconda | 静默安装 + conda 镜像配置 |
| **大数据** | Hadoop | Standalone / 分布式 (NameNode/DataNode 角色分配) |
| **大数据** | Spark | Standalone / YARN / Local |
| **大数据** | Flink | Standalone / YARN |
| **大数据** | Zookeeper | Standalone / 集群 (自动分配 myid) |
| **大数据** | Kafka | Broker 集群 (自动分配 broker_id) |
| **大数据** | HBase | Master / RegionServer 集群 |
| **大数据** | Flume | 单节点 Agent |
| **数据库** | MySQL | apt/yum 包管理器安装 |
| **数据库** | Redis | apt/yum 包管理器安装 |

## 功能特性

- **主机管理** — 添加/编辑/删除远程主机，SSH 连接测试，实时系统监控 (CPU/内存/磁盘)
- **Agent 管理** — 一键安装 Agent 到远程主机，自动注册与心跳保活
- **软件部署** — 版本选择、多主机批量部署、实时进度与日志
- **服务管理** — 远程启动/停止/重启已安装的大数据服务
- **配置管理** — 在线查看和编辑远程主机上的配置文件 (如 hdfs-site.xml)
- **卸载中心** — 统一管理已安装软件的卸载
- **环境初始化** — 批量配置免密登录、hosts 文件、关闭防火墙等
- **批量安装** — 一次选择多个组件、多台主机，按依赖顺序自动部署
- **Web 终端** — 浏览器内直接操作远程主机终端 (基于 PTY)
- **任务中心** — 所有部署/卸载/启停任务的历史记录和实时日志
- **镜像源管理** — 支持 Apache 官方 / 清华 / 阿里云 / 华为镜像，一键切换
- **JWT 认证** — 管理员账户登录，密码加密存储
- **Docker 部署** — 多阶段构建，一条命令启动生产环境

## 技术栈

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端** | Vue 3 + Element Plus + Vite | 组合式 API，响应式布局 |
| **后端** | FastAPI + SQLAlchemy + SQLite | 异步架构，WAL 模式 |
| **Agent** | Go + gorilla/websocket | 轻量级二进制，交叉编译 |
| **部署** | Docker + docker-compose | 多阶段构建，一键启动 |
| **认证** | JWT + Fernet 加密 | 密码和 SSH 密钥加密存储 |

## 快速开始

### 方式一：Docker 部署 (推荐)

```bash
git clone https://github.com/Strawberry040607/bigdata-build-tools.git
cd bigdata-build-tools
docker compose up -d --build
# 访问 http://localhost:8000
```

### 方式二：本地开发

**启动后端：**

```bash
cd backend
python -m venv venv

# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt
python run.py
# 后端运行在 http://localhost:8000
```

**启动前端：**

```bash
cd frontend
npm install
npm run dev
# 前端运行在 http://localhost:3000
```

### Agent 安装

在管理界面添加主机后，复制安装命令到目标 Linux 服务器执行：

```bash
curl -sSL http://<服务器IP>:8000/api/agent/install.sh | sudo bash -s -- <服务器IP>
```

## 使用流程

1. **首次登录** → 设置管理员账户和密码
2. **添加主机** → 填写 IP/用户名/密码，测试 SSH 连接
3. **安装 Agent** → 复制安装命令到远程主机执行
4. **系统设置** → 选择下载镜像源、部署用户等
5. **环境初始化** → 批量配置 hosts、免密登录
6. **安装软件** → 选择软件和版本，指定目标主机，一键部署
7. **服务管理** → 启动/停止/重启已安装的服务

## 项目结构

```
bigdata-build-tools/
├── agent/                          # Go Agent (部署到远程主机)
│   ├── main.go                     #   入口 + 注册 + 信号处理
│   ├── client.go                   #   WebSocket 客户端 + 重连
│   ├── task.go                     #   任务执行引擎
│   ├── software_detection.go       #   11种软件自动检测
│   ├── system_metrics.go           #   系统指标采集
│   └── terminal.go                 #   PTY 终端管理
│
├── backend/                        # FastAPI 后端
│   ├── app/
│   │   ├── api/                    #   路由层
│   │   │   ├── agent/              #     Agent 注册/安装
│   │   │   ├── software/           #     11种软件的部署 API
│   │   │   ├── hosts.py            #     主机管理
│   │   │   ├── agent_ws.py         #     WebSocket 通信枢纽
│   │   │   └── terminal.py         #     Web 终端
│   │   ├── core/                   #   核心模块 (认证/配置/数据库)
│   │   ├── models/                 #   SQLAlchemy 数据模型
│   │   ├── schemas/                #   Pydantic 请求/响应模型
│   │   └── services/               #   业务逻辑层
│   │       └── scripts/            #     Bash 脚本生成器 (每软件一个)
│   └── requirements.txt
│
├── frontend/                       # Vue 3 前端
│   ├── src/
│   │   ├── api/                    #   API 调用层
│   │   ├── views/                  #   页面组件
│   │   │   └── software/           #     各软件管理页面
│   │   ├── components/             #   可复用组件
│   │   ├── composables/            #   组合式函数
│   │   ├── stores/                 #   Pinia 状态管理
│   │   └── router/                 #   路由配置
│   └── package.json
│
├── Dockerfile                      # 多阶段 Docker 构建
├── docker-compose.yml              # Docker Compose 配置
└── start.sh / start.bat            # 本地启动脚本
```

## API 文档

启动后端后访问自动生成的交互式文档：
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 环境要求

| 组件 | 最低版本 |
|------|----------|
| Python | 3.11+ |
| Node.js | 18+ |
| Go (仅编译 Agent) | 1.21+ |
| Docker (生产部署) | 24+ |
| 目标主机 | CentOS 7+ / Ubuntu 18.04+ |

## License

MIT License
