"""
Software Version Scraper
- Scrapes Hadoop versions from Apache Archive (all versions)
- Scrapes Zookeeper versions from Apache Archive
- Stores in SoftwareVersion table
- 重要: 同步 HTTP 请求通过 asyncio.to_thread 在线程池中执行，避免阻塞事件循环
"""
import re
import os
import asyncio
import logging
import requests
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from app.models.models import SoftwareVersion

# 日志配置: 同时输出到控制台和文件
os.makedirs("logs", exist_ok=True)
logger = logging.getLogger("scraper")
logger.setLevel(logging.INFO)
if not logger.handlers:
    # 文件 handler
    fh = logging.FileHandler("logs/scraper.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)
    # 控制台 handler
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("[Scraper] %(message)s"))
    logger.addHandler(ch)

# 国内镜像优先，archive.apache.org 国内经常超时
# 清华镜像只保留最新几个版本，archive 有全部历史版本
HADOOP_MIRROR_URLS = [
    "https://archive.apache.org/dist/hadoop/common/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/hadoop/common/",
    "https://mirrors.aliyun.com/apache/hadoop/common/",
]
ZK_MIRROR_URLS = [
    "https://archive.apache.org/dist/zookeeper/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/zookeeper/",
    "https://mirrors.aliyun.com/apache/zookeeper/",
]

# Spark 镜像源
SPARK_MIRROR_URLS = [
    "https://archive.apache.org/dist/spark/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/spark/",
    "https://mirrors.aliyun.com/apache/spark/",
]

# Flink 镜像源
FLINK_MIRROR_URLS = [
    "https://archive.apache.org/dist/flink/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/flink/",
    "https://mirrors.aliyun.com/apache/flink/",
]

# Flume 镜像源
FLUME_MIRROR_URLS = [
    "https://archive.apache.org/dist/flume/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/flume/",
    "https://mirrors.aliyun.com/apache/flume/",
]

# Kafka 镜像源
KAFKA_MIRROR_URLS = [
    "https://archive.apache.org/dist/kafka/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/kafka/",
    "https://mirrors.aliyun.com/apache/kafka/",
]

# HBase 镜像源
HBASE_MIRROR_URLS = [
    "https://archive.apache.org/dist/hbase/",
    "https://mirrors.tuna.tsinghua.edu.cn/apache/hbase/",
    "https://mirrors.aliyun.com/apache/hbase/",
]

# Anaconda 官方 archive (清华镜像下载已 403，改用官方源)
ANACONDA_ARCHIVE_URL = "https://repo.anaconda.com/archive/"

# 下载地址使用 archive（稳定），国内用户可自行替换
HADOOP_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/hadoop/common"
ZK_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/zookeeper"
SPARK_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/spark"
FLINK_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/flink"
FLUME_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/flume"
KAFKA_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/kafka"
HBASE_DOWNLOAD_MIRROR = "https://archive.apache.org/dist/hbase"


def _scrape_versions_from_mirrors(mirror_urls: list[str], pattern: re.Pattern, timeout: int = 10) -> set[str]:
    """
    从多个镜像源爬取版本号，合并去重。
    国内镜像(清华/阿里)只保留最新几个版本，archive 有全部历史版本。
    策略: 先试国内镜像(快)，再试 archive(全)，合并结果。
    """
    all_versions = set()
    for url in mirror_urls:
        try:
            # archive 超时时间更长(30s)，国内镜像用短超时(10s)
            t = 30 if "archive.apache.org" in url else timeout
            resp = requests.get(url, timeout=t)
            resp.raise_for_status()
            matches = pattern.findall(resp.text)
            if matches:
                before = len(all_versions)
                all_versions.update(matches)
                logger.info(f"{url} → 获取 {len(matches)} 个版本 (新增 {len(all_versions) - before})")
            else:
                logger.warning(f"{url} → 未匹配到版本")
        except Exception as e:
            logger.error(f"{url} 失败: {e}")
    return all_versions


def scrape_hadoop_versions() -> list[dict]:
    """
    Scrape Hadoop versions from mirrors (Tsinghua → Aliyun → Archive).
    多源合并: 国内镜像出最新版本，archive 出全部历史版本。
    """
    pattern = re.compile(r'hadoop-(\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(HADOOP_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Hadoop 版本爬取失败")
        return []

    # Filter: only 2.x and 3.x, sorted descending
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 2],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    # Find latest for each major version
    latest_3x = next((v for v in filtered if v.startswith('3.')), None)

    versions = []
    for v in filtered:
        download_url = f"{HADOOP_DOWNLOAD_MIRROR}/hadoop-{v}/hadoop-{v}.tar.gz"

        # aarch64 available for 3.3+
        download_url_aarch64 = None
        parts = v.split('.')
        major, minor = int(parts[0]), int(parts[1])
        if major >= 3 and minor >= 3:
            download_url_aarch64 = f"{HADOOP_DOWNLOAD_MIRROR}/hadoop-{v}/hadoop-{v}-aarch64.tar.gz"

        is_latest = 1 if v == latest_3x else 0

        versions.append({
            "software_type": "hadoop",
            "version": v,
            "release_date": f"{'3.x' if major == 3 else '2.x'} series",
            "download_url": download_url,
            "download_url_aarch64": download_url_aarch64,
            "is_latest": is_latest,
        })

    logger.info(f"Hadoop 版本数: {len(versions)}")
    return versions


def _zk_download_url(version: str) -> str:
    """根据版本号生成 Zookeeper 下载地址"""
    parts = version.split('.')
    major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    # 3.5.5+ 使用 apache-zookeeper-X.Y.Z-bin.tar.gz
    # 3.5.0~3.5.4 和 3.4.x 使用 zookeeper-X.Y.Z.tar.gz (source+bin 合一)
    if major >= 3 and (minor > 5 or (minor == 5 and patch >= 5)):
        return f"{ZK_DOWNLOAD_MIRROR}/zookeeper-{version}/apache-zookeeper-{version}-bin.tar.gz"
    return f"{ZK_DOWNLOAD_MIRROR}/zookeeper-{version}/zookeeper-{version}.tar.gz"


def scrape_zookeeper_versions() -> list[dict]:
    """
    Scrape Zookeeper versions from mirrors (Tsinghua → Aliyun → Archive).
    多源合并: 国内镜像出最新版本，archive 出全部历史版本。
    """
    pattern = re.compile(r'zookeeper-(\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(ZK_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Zookeeper 版本爬取失败")
        return []

    # Filter: only 3.x, sorted descending
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 3],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0] if filtered else None

    versions = []
    for v in filtered:
        versions.append({
            "software_type": "zookeeper",
            "version": v,
            "release_date": "3.x series",
            "download_url": _zk_download_url(v),
            "download_url_aarch64": None,  # Zookeeper 是纯 Java，无需区分架构
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Zookeeper 版本数: {len(versions)}")
    return versions


async def sync_zookeeper_versions(session: AsyncSession) -> dict:
    """
    Scrape and sync Zookeeper versions into the database.
    """
    # 在线程池中执行同步 HTTP 请求，不阻塞事件循环
    versions = await asyncio.to_thread(scrape_zookeeper_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    # Clear old zookeeper versions
    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "zookeeper")
    )

    # Insert new versions
    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已从 Apache Archive 同步 {len(versions)} 个 Zookeeper 版本",
        "count": len(versions)
    }


async def sync_hadoop_versions(session: AsyncSession) -> dict:
    """
    Scrape and sync Hadoop versions into the database.
    """
    # 在线程池中执行同步 HTTP 请求，不阻塞事件循环
    versions = await asyncio.to_thread(scrape_hadoop_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    # Clear old hadoop versions
    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "hadoop")
    )

    # Insert new versions
    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已从 Apache Archive 同步 {len(versions)} 个 Hadoop 版本",
        "count": len(versions)
    }


# ==================== Spark ====================

def scrape_spark_versions() -> list[dict]:
    """
    Scrape Spark versions from mirrors.
    Spark 下载命名: spark-{version}/spark-{version}-bin-hadoop3.tgz
    """
    # spark-3.5.4/ 或 spark-3.4.1/
    pattern = re.compile(r'spark-(\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(SPARK_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Spark 版本爬取失败")
        return []

    # Filter: only 3.x and 2.x
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 2],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0]

    versions = []
    for v in filtered:
        major = int(v.split('.')[0])
        # Spark 3.x 默认绑定 Hadoop 3，Spark 2.x 绑定 Hadoop 2.7
        if major >= 3:
            hadoop_suffix = "hadoop3"
        else:
            hadoop_suffix = "hadoop2.7"

        download_url = f"{SPARK_DOWNLOAD_MIRROR}/spark-{v}/spark-{v}-bin-{hadoop_suffix}.tgz"

        versions.append({
            "software_type": "spark",
            "version": v,
            "release_date": f"{major}.x series",
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Spark 版本数: {len(versions)}")
    return versions


async def sync_spark_versions(session: AsyncSession) -> dict:
    """Scrape and sync Spark versions into the database."""
    versions = await asyncio.to_thread(scrape_spark_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "spark")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 Spark 版本",
        "count": len(versions)
    }


# ==================== Flink ====================

def scrape_flink_versions() -> list[dict]:
    """
    Scrape Flink versions from mirrors.
    Flink 下载命名: flink-{version}/flink-{version}-bin-scala_2.12.tgz
    """
    # flink-1.20.1/ 格式
    pattern = re.compile(r'flink-(\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(FLINK_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Flink 版本爬取失败")
        return []

    # Filter: 1.x+
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 1],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0]

    versions = []
    for v in filtered:
        parts = v.split('.')
        major, minor = int(parts[0]), int(parts[1])
        # Flink 1.15+ 默认 scala 2.12，更早版本也是 2.12
        download_url = f"{FLINK_DOWNLOAD_MIRROR}/flink-{v}/flink-{v}-bin-scala_2.12.tgz"

        versions.append({
            "software_type": "flink",
            "version": v,
            "release_date": f"{major}.{minor}.x series",
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Flink 版本数: {len(versions)}")
    return versions


async def sync_flink_versions(session: AsyncSession) -> dict:
    """Scrape and sync Flink versions into the database."""
    versions = await asyncio.to_thread(scrape_flink_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "flink")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 Flink 版本",
        "count": len(versions)
    }


# ==================== Flume ====================

def scrape_flume_versions() -> list[dict]:
    """
    Scrape Flume versions from mirrors.
    Flume 下载命名: {version}/apache-flume-{version}-bin.tar.gz
    """
    # 1.9.0/ 或 1.11.0/ 格式，用 [">] 锚定避免误匹配子项目目录
    pattern = re.compile(r'[">](\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(FLUME_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Flume 版本爬取失败")
        return []

    # Filter: 1.x+
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 1],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0]

    versions = []
    for v in filtered:
        download_url = f"{FLUME_DOWNLOAD_MIRROR}/{v}/apache-flume-{v}-bin.tar.gz"

        versions.append({
            "software_type": "flume",
            "version": v,
            "release_date": f"{v.split('.')[0]}.x series",
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Flume 版本数: {len(versions)}")
    return versions


async def sync_flume_versions(session: AsyncSession) -> dict:
    """Scrape and sync Flume versions into the database."""
    versions = await asyncio.to_thread(scrape_flume_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "flume")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 Flume 版本",
        "count": len(versions)
    }


# ==================== Kafka ====================

def scrape_kafka_versions() -> list[dict]:
    """
    Scrape Kafka versions from mirrors.
    Kafka 下载命名: {version}/kafka_{scala_version}-{version}.tgz
    """
    # 3.9.0/ 或 2.8.1/ 格式，用 [">] 锚定避免误匹配子项目目录
    pattern = re.compile(r'[">](\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(KAFKA_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，Kafka 版本爬取失败")
        return []

    # Filter: 2.x+ (现代版本)
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 2],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0]

    versions = []
    for v in filtered:
        major = int(v.split('.')[0])
        # Kafka 3.x+ 默认 Scala 2.13，2.x 用 2.13 也可以
        scala_ver = "2.13"
        download_url = f"{KAFKA_DOWNLOAD_MIRROR}/{v}/kafka_{scala_ver}-{v}.tgz"

        versions.append({
            "software_type": "kafka",
            "version": v,
            "release_date": f"{major}.x series",
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Kafka 版本数: {len(versions)}")
    return versions


async def sync_kafka_versions(session: AsyncSession) -> dict:
    """Scrape and sync Kafka versions into the database."""
    versions = await asyncio.to_thread(scrape_kafka_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "kafka")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 Kafka 版本",
        "count": len(versions)
    }


# ==================== HBase ====================

def scrape_hbase_versions() -> list[dict]:
    """
    Scrape HBase versions from mirrors.
    HBase 下载命名: {version}/hbase-{version}-bin.tar.gz

    注意: archive 目录下有 hbase-thirdparty-X.Y.Z/、hbase-connectors-X.Y.Z/ 等子项目，
    以及 3.0.0-alpha-1/ 等预览版，正则必须精确匹配纯版本号目录。
    """
    # 只匹配紧跟在 " 或 > 后面的纯版本号目录，如 "2.5.7/" 或 >2.5.7/
    # 排除 hbase-thirdparty-3.4.0/、hbase-connectors-1.0.0/、3.0.0-alpha-1/ 等
    pattern = re.compile(r'[">](\d+\.\d+\.\d+)/')
    all_versions = _scrape_versions_from_mirrors(HBASE_MIRROR_URLS, pattern)

    if not all_versions:
        logger.error("所有源不可用，HBase 版本爬取失败")
        return []

    # Filter: 2.x+ 稳定版 (HBase 3.x 目前只有 alpha/beta，已被正则排除)
    filtered = sorted(
        [v for v in all_versions if int(v.split('.')[0]) >= 2],
        key=lambda v: [int(x) for x in v.split('.')], reverse=True
    )

    if not filtered:
        return []

    latest = filtered[0]

    versions = []
    for v in filtered:
        major = int(v.split('.')[0])
        download_url = f"{HBASE_DOWNLOAD_MIRROR}/{v}/hbase-{v}-bin.tar.gz"

        versions.append({
            "software_type": "hbase",
            "version": v,
            "release_date": f"{major}.x series",
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"HBase 版本数: {len(versions)}")
    return versions


async def sync_hbase_versions(session: AsyncSession) -> dict:
    """Scrape and sync HBase versions into the database."""
    versions = await asyncio.to_thread(scrape_hbase_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "hbase")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 HBase 版本",
        "count": len(versions)
    }


# ==================== Anaconda ====================

def scrape_anaconda_versions() -> list[dict]:
    """
    Scrape Anaconda3 versions from repo.anaconda.com/archive/.
    文件命名: Anaconda3-{version}-Linux-x86_64.sh
    例: Anaconda3-2024.10-1-Linux-x86_64.sh

    注意: 清华镜像下载已返回 403，统一使用官方源。
    """
    pattern = re.compile(r'Anaconda3-(\d{4}\.\d{2}-\d+)-Linux-x86_64\.sh')

    all_versions = set()
    try:
        resp = requests.get(ANACONDA_ARCHIVE_URL, timeout=30)
        resp.raise_for_status()
        matches = pattern.findall(resp.text)
        if matches:
            all_versions.update(matches)
            logger.info(f"{ANACONDA_ARCHIVE_URL} → 获取 {len(matches)} 个 Anaconda 版本")
        else:
            logger.warning(f"{ANACONDA_ARCHIVE_URL} → 未匹配到 Anaconda 版本")
    except Exception as e:
        logger.error(f"{ANACONDA_ARCHIVE_URL} 失败: {e}")

    if not all_versions:
        logger.error("Anaconda 版本爬取失败")
        return []

    # 按版本号降序排列 (YYYY.MM-N)
    filtered = sorted(all_versions, key=lambda v: v, reverse=True)

    # 只保留最近 20 个版本
    filtered = filtered[:20]

    latest = filtered[0]

    versions = []
    for v in filtered:
        download_url = f"{ANACONDA_ARCHIVE_URL}Anaconda3-{v}-Linux-x86_64.sh"

        versions.append({
            "software_type": "anaconda",
            "version": v,
            "release_date": v.split("-")[0],  # YYYY.MM
            "download_url": download_url,
            "download_url_aarch64": None,
            "is_latest": 1 if v == latest else 0,
        })

    logger.info(f"Anaconda 版本数: {len(versions)}")
    return versions


async def sync_anaconda_versions(session: AsyncSession) -> dict:
    """Scrape and sync Anaconda versions into the database."""
    versions = await asyncio.to_thread(scrape_anaconda_versions)
    if not versions:
        return {"success": False, "message": "爬取失败或未找到版本", "count": 0}

    await session.execute(
        delete(SoftwareVersion).where(SoftwareVersion.software_type == "anaconda")
    )

    for v in versions:
        sv = SoftwareVersion(
            software_type=v["software_type"],
            version=v["version"],
            release_date=v["release_date"],
            download_url=v["download_url"],
            download_url_aarch64=v["download_url_aarch64"],
            is_latest=v["is_latest"],
            scraped_at=datetime.utcnow()
        )
        session.add(sv)

    await session.commit()

    return {
        "success": True,
        "message": f"已同步 {len(versions)} 个 Anaconda 版本",
        "count": len(versions)
    }
