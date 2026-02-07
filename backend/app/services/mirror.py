"""
下载镜像源管理 - URL 重写工具

在部署时根据用户配置的镜像源偏好，将数据库中存储的默认下载 URL
重写为用户选择的镜像地址。无需重新同步版本即可切换镜像。
"""
import json
import os

_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "downloader_config.json")
_CONFIG_PATH = os.path.abspath(_CONFIG_PATH)

# ========== 镜像源映射 ==========

APACHE_MIRRORS = {
    "archive": {
        "name": "Apache Archive (官方)",
        "base": "https://archive.apache.org/dist/",
        "desc": "官方存档，版本最全，海外服务器",
    },
    "tsinghua": {
        "name": "清华大学镜像",
        "base": "https://mirrors.tuna.tsinghua.edu.cn/apache/",
        "desc": "国内速度快，仅保留最新几个版本",
    },
    "aliyun": {
        "name": "阿里云镜像",
        "base": "https://mirrors.aliyun.com/apache/",
        "desc": "国内速度快，仅保留最新几个版本",
    },
    "huawei": {
        "name": "华为云镜像",
        "base": "https://mirrors.huaweicloud.com/apache/",
        "desc": "国内速度快，仅保留最新几个版本",
    },
}

ANACONDA_MIRRORS = {
    "official": {
        "name": "Anaconda 官方",
        "base": "https://repo.anaconda.com/archive/",
        "desc": "官方源，稳定可靠",
    },
    "tsinghua": {
        "name": "清华大学镜像",
        "base": "https://mirrors.tuna.tsinghua.edu.cn/anaconda/archive/",
        "desc": "国内速度快，可能有访问限制",
    },
    "bfsu": {
        "name": "北外镜像",
        "base": "https://mirrors.bfsu.edu.cn/anaconda/archive/",
        "desc": "国内教育网镜像",
    },
}

# 默认 base URL (数据库中存储的格式)
_APACHE_DEFAULT_BASE = "https://archive.apache.org/dist/"
_ANACONDA_DEFAULT_BASE = "https://repo.anaconda.com/archive/"


def _load_mirror_config() -> dict:
    """读取镜像配置"""
    try:
        with open(_CONFIG_PATH, "r") as f:
            config = json.load(f)
        return config.get("mirrors", {})
    except Exception:
        return {}


def rewrite_mirror_url(url: str) -> str:
    """
    根据用户的镜像偏好重写下载 URL。

    - Apache 系: archive.apache.org/dist/... → 用户选择的镜像/...
    - Anaconda: repo.anaconda.com/archive/... → 用户选择的镜像/...
    - 其他 URL: 原样返回
    """
    mirrors = _load_mirror_config()

    # Apache 系软件
    if _APACHE_DEFAULT_BASE in url:
        key = mirrors.get("apache", "archive")
        mirror = APACHE_MIRRORS.get(key)
        if mirror and key != "archive":
            return url.replace(_APACHE_DEFAULT_BASE, mirror["base"])

    # Anaconda
    if _ANACONDA_DEFAULT_BASE in url:
        key = mirrors.get("anaconda", "official")
        mirror = ANACONDA_MIRRORS.get(key)
        if mirror and key != "official":
            return url.replace(_ANACONDA_DEFAULT_BASE, mirror["base"])

    return url
