"""
Software Management API Package
聚合所有子模块路由，对外暴露单一 router。
"""
from fastapi import APIRouter

from app.api.software.common import router as common_router
from app.api.software.jdk import router as jdk_router
from app.api.software.hadoop import router as hadoop_router
from app.api.software.zookeeper import router as zookeeper_router
from app.api.software.spark import router as spark_router
from app.api.software.flink import router as flink_router
from app.api.software.flume import router as flume_router
from app.api.software.kafka import router as kafka_router
from app.api.software.hbase import router as hbase_router
from app.api.software.mysql import router as mysql_router
from app.api.software.anaconda import router as anaconda_router
from app.api.software.redis import router as redis_router
from app.api.software.env_init import router as env_init_router
from app.api.software.batch import router as batch_router
from app.api.software.settings import router as settings_router

router = APIRouter()

router.include_router(common_router)
router.include_router(jdk_router)
router.include_router(hadoop_router)
router.include_router(zookeeper_router)
router.include_router(spark_router)
router.include_router(flink_router)
router.include_router(flume_router)
router.include_router(kafka_router)
router.include_router(hbase_router)
router.include_router(mysql_router)
router.include_router(redis_router)
router.include_router(anaconda_router)
router.include_router(env_init_router)
router.include_router(batch_router)
router.include_router(settings_router)

__all__ = ["router"]
