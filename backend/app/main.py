"""
Hadoop Cluster Deployer - Main Application
"""
import logging
from pathlib import Path
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager

from app.core.database import create_tables
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.auth import get_current_user
from app.api import hosts, agent, agent_ws, software, terminal, config
from app.api.auth import router as auth_router

logger = logging.getLogger(__name__)

# ── 前端静态文件 (Docker 部署时由 vite build 产出) ──
_FRONTEND_DIST = Path(__file__).parent.parent / "static" / "dist"
_HAS_FRONTEND = _FRONTEND_DIST.is_dir()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler"""
    # Initialize centralized logging
    setup_logging(debug=settings.DEBUG)

    # Startup: create database tables
    await create_tables()
    logger.info("Database initialized")
    yield
    # Shutdown: cleanup WebSocket connections and background tasks
    logger.info("Application shutting down...")
    await agent_ws.shutdown_cleanup()


app = FastAPI(
    title="Hadoop Cluster Deployer",
    description="自动化部署 Hadoop 集群的工具，支持插件扩展",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration — 仅允许同源 + 开发端口
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== Public routes (no auth) =====
app.include_router(auth_router, prefix="/api/auth", tags=["认证"])

# Agent routes — Agent 用自己的 token 认证，不走 JWT
app.include_router(agent.router, prefix="/api/agent", tags=["Agent 管理"])
app.include_router(agent_ws.router, prefix="/api/agent", tags=["Agent WebSocket"])

# Terminal WebSocket — 自行验证 JWT (WebSocket 不走 Depends)
app.include_router(terminal.router, prefix="/api/terminal", tags=["终端"])

# ===== Protected routes (require JWT) =====
auth_deps = [Depends(get_current_user)]
app.include_router(
    hosts.router, prefix="/api/hosts", tags=["主机管理"],
    dependencies=auth_deps,
)
app.include_router(
    software.router, prefix="/api/software", tags=["软件管理"],
    dependencies=auth_deps,
)
app.include_router(
    config.router, prefix="/api/config", tags=["配置管理"],
    dependencies=auth_deps,
)


# ===== Frontend SPA Hosting (Docker production mode) =====
if _HAS_FRONTEND:
    app.mount(
        "/assets",
        StaticFiles(directory=_FRONTEND_DIST / "assets"),
        name="frontend-assets",
    )


@app.get("/")
async def root():
    if _HAS_FRONTEND:
        return FileResponse(_FRONTEND_DIST / "index.html")
    return {
        "message": "Hadoop Cluster Deployer API",
        "docs": "/docs",
        "version": "1.0.0"
    }


@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}


# SPA catch-all: 非 API 路径返回 index.html，由 Vue Router 处理
if _HAS_FRONTEND:
    @app.get("/{path:path}")
    async def spa_fallback(path: str):
        # 安全: 禁止路径穿越
        if ".." in path:
            return FileResponse(_FRONTEND_DIST / "index.html")
        file = _FRONTEND_DIST / path
        if file.is_file():
            return FileResponse(file)
        return FileResponse(_FRONTEND_DIST / "index.html")
