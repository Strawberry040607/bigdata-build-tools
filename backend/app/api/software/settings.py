"""
Settings — downloader preference & deploy user configuration.
"""
from fastapi import APIRouter, HTTPException
import json
import os
import re

router = APIRouter()

# ---------------------------------------------------------------------------
# Config file path
# ---------------------------------------------------------------------------
_DOWNLOADER_CONFIG_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "downloader_config.json")
)

# ---------------------------------------------------------------------------
# Available downloaders
# ---------------------------------------------------------------------------
DOWNLOADERS = [
    {
        "id": "aria2c",
        "name": "aria2c",
        "description": "多线程分段下载，速度最快 (16 连接并行)",
        "install_cmd": {"apt": "apt-get install -y aria2", "yum": "yum install -y aria2", "dnf": "dnf install -y aria2"},
        "auto_install": True,
    },
    {
        "id": "axel",
        "name": "axel",
        "description": "多线程下载加速器 (8 连接并行)",
        "install_cmd": {"apt": "apt-get install -y axel", "yum": "yum install -y axel", "dnf": "dnf install -y axel"},
        "auto_install": True,
    },
    {
        "id": "wget",
        "name": "wget",
        "description": "单线程下载，系统自带",
        "install_cmd": {},
        "auto_install": False,
    },
    {
        "id": "curl",
        "name": "curl",
        "description": "单线程下载，系统自带",
        "install_cmd": {},
        "auto_install": False,
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _load_deploy_config() -> dict:
    """读取部署配置 (下载器 + 部署用户)"""
    try:
        with open(_DOWNLOADER_CONFIG_PATH, "r") as f:
            return json.load(f)
    except Exception:
        return {"preferred": "aria2c", "auto_install": True, "deploy_user": "root"}


def _save_deploy_config(config: dict):
    """保存部署配置"""
    with open(_DOWNLOADER_CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)


# ---------------------------------------------------------------------------
# Downloader settings
# ---------------------------------------------------------------------------
@router.get("/settings/downloader")
async def get_downloader_settings():
    """获取下载器配置"""
    config = _load_deploy_config()
    return {
        "preferred": config.get("preferred", "aria2c"),
        "auto_install": config.get("auto_install", True),
        "downloaders": DOWNLOADERS,
    }


@router.put("/settings/downloader")
async def update_downloader_settings(request: dict):
    """更新下载器配置"""
    preferred = request.get("preferred", "aria2c")
    auto_install = request.get("auto_install", True)

    valid_ids = [d["id"] for d in DOWNLOADERS]
    if preferred not in valid_ids:
        raise HTTPException(status_code=400, detail=f"不支持的下载器: {preferred}")

    config = _load_deploy_config()
    config.update({"preferred": preferred, "auto_install": auto_install})
    _save_deploy_config(config)

    return {"success": True, "message": f"下载器已设置为 {preferred}", **config}


# ---------------------------------------------------------------------------
# Deploy user settings
# ---------------------------------------------------------------------------
@router.get("/settings/deploy-user")
async def get_deploy_user_settings():
    """获取部署用户配置"""
    config = _load_deploy_config()
    return {"deploy_user": config.get("deploy_user", "root")}


@router.put("/settings/deploy-user")
async def update_deploy_user_settings(request: dict):
    """更新部署用户配置"""
    deploy_user = request.get("deploy_user", "root").strip()

    if not deploy_user:
        raise HTTPException(status_code=400, detail="用户名不能为空")

    if not re.match(r'^[a-z_][a-z0-9_-]*$', deploy_user):
        raise HTTPException(status_code=400, detail="用户名格式不合法 (只允许小写字母、数字、下划线、连字符)")

    config = _load_deploy_config()
    config["deploy_user"] = deploy_user
    _save_deploy_config(config)

    return {"success": True, "message": f"部署用户已设置为 {deploy_user}", "deploy_user": deploy_user}


# ---------------------------------------------------------------------------
# Mirror settings
# ---------------------------------------------------------------------------
@router.get("/settings/mirrors")
async def get_mirror_settings():
    """获取镜像源配置"""
    from app.services.mirror import APACHE_MIRRORS, ANACONDA_MIRRORS

    config = _load_deploy_config()
    mirrors = config.get("mirrors", {})

    return {
        "apache": mirrors.get("apache", "archive"),
        "anaconda": mirrors.get("anaconda", "official"),
        "apache_options": [
            {"id": k, **v} for k, v in APACHE_MIRRORS.items()
        ],
        "anaconda_options": [
            {"id": k, **v} for k, v in ANACONDA_MIRRORS.items()
        ],
    }


@router.put("/settings/mirrors")
async def update_mirror_settings(request: dict):
    """更新镜像源配置"""
    from app.services.mirror import APACHE_MIRRORS, ANACONDA_MIRRORS

    apache = request.get("apache", "archive")
    anaconda = request.get("anaconda", "official")

    if apache not in APACHE_MIRRORS:
        raise HTTPException(status_code=400, detail=f"不支持的 Apache 镜像: {apache}")
    if anaconda not in ANACONDA_MIRRORS:
        raise HTTPException(status_code=400, detail=f"不支持的 Anaconda 镜像: {anaconda}")

    config = _load_deploy_config()
    config["mirrors"] = {"apache": apache, "anaconda": anaconda}
    _save_deploy_config(config)

    apache_name = APACHE_MIRRORS[apache]["name"]
    anaconda_name = ANACONDA_MIRRORS[anaconda]["name"]
    return {
        "success": True,
        "message": f"镜像已设置: Apache → {apache_name}, Anaconda → {anaconda_name}",
        "mirrors": config["mirrors"],
    }
