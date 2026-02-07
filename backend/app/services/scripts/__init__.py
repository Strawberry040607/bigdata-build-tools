"""
脚本生成器模块
- 为每种软件生成安装用的 bash 脚本
- Agent 通过 execute_script 任务类型执行这些脚本
- 脚本中使用 [PROGRESS:xx] 和 [STATUS:xxx] 标记上报进度和状态
- 脚本读取全局部署用户配置，用于 chown / su 运行
"""
from app.services.scripts.jdk import generate_jdk_install_script
from app.services.scripts.hadoop import generate_hadoop_install_script
from app.services.scripts.zookeeper import generate_zookeeper_install_script
from app.services.scripts.mysql import generate_mysql_install_script
from app.services.scripts.spark import generate_spark_install_script
from app.services.scripts.flink import generate_flink_install_script
from app.services.scripts.flume import generate_flume_install_script
from app.services.scripts.kafka import generate_kafka_install_script
from app.services.scripts.hbase import generate_hbase_install_script
from app.services.scripts.redis import generate_redis_install_script
from app.services.scripts.anaconda import generate_anaconda_install_script
from app.services.scripts.uninstall import generate_uninstall_script
from app.services.scripts.service_control import generate_service_script

__all__ = [
    "generate_jdk_install_script",
    "generate_hadoop_install_script",
    "generate_zookeeper_install_script",
    "generate_mysql_install_script",
    "generate_spark_install_script",
    "generate_flink_install_script",
    "generate_flume_install_script",
    "generate_kafka_install_script",
    "generate_hbase_install_script",
    "generate_redis_install_script",
    "generate_anaconda_install_script",
    "generate_uninstall_script",
    "generate_service_script",
]
