"""
Hadoop Configuration Generator
Generates XML config files for Hadoop cluster deployment.
"""
from typing import List, Dict, Any


def generate_core_site(namenode_host: str, custom: Dict[str, Any] = {}) -> str:
    """Generate core-site.xml content"""
    props = {
        "fs.defaultFS": f"hdfs://{namenode_host}:9000",
        "hadoop.tmp.dir": "/opt/module/hadoop/tmp",
        "hadoop.http.staticuser.user": "root",
    }
    props.update(custom.get("core-site", {}))
    return _build_xml(props)


def generate_hdfs_site(
    namenode_host: str,
    replication: int = 3,
    namenode_port: int = 9870,
    secondary_namenode_host: str = None,
    custom: Dict[str, Any] = {}
) -> str:
    """Generate hdfs-site.xml content"""
    props = {
        "dfs.replication": str(replication),
        "dfs.namenode.http-address": f"{namenode_host}:{namenode_port}",
        "dfs.namenode.name.dir": "file:///opt/module/hadoop/data/namenode",
        "dfs.datanode.data.dir": "file:///opt/module/hadoop/data/datanode",
        "dfs.permissions.enabled": "false",
    }
    if secondary_namenode_host:
        props["dfs.namenode.secondary.http-address"] = f"{secondary_namenode_host}:9868"
    props.update(custom.get("hdfs-site", {}))
    return _build_xml(props)


def generate_yarn_site(
    resourcemanager_host: str,
    custom: Dict[str, Any] = {}
) -> str:
    """Generate yarn-site.xml content"""
    props = {
        "yarn.nodemanager.aux-services": "mapreduce_shuffle",
        "yarn.resourcemanager.hostname": resourcemanager_host,
        "yarn.nodemanager.env-whitelist": (
            "JAVA_HOME,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,"
            "HADOOP_CONF_DIR,CLASSPATH_PREPEND_DISTCACHE,"
            "HADOOP_YARN_HOME,HADOOP_HOME,PATH,LANG,TZ"
        ),
    }
    props.update(custom.get("yarn-site", {}))
    return _build_xml(props)


def generate_mapred_site(custom: Dict[str, Any] = {}) -> str:
    """Generate mapred-site.xml content"""
    props = {
        "mapreduce.framework.name": "yarn",
        "mapreduce.application.classpath": (
            "$HADOOP_HOME/share/hadoop/mapreduce/*:"
            "$HADOOP_HOME/share/hadoop/mapreduce/lib/*"
        ),
    }
    props.update(custom.get("mapred-site", {}))
    return _build_xml(props)


def generate_workers(datanode_hosts: List[str]) -> str:
    """Generate workers file content (one hostname/IP per line)"""
    return "\n".join(datanode_hosts) + "\n"


def generate_hadoop_env(java_home: str = "", hadoop_home: str = "") -> str:
    """Generate hadoop-env.sh additions"""
    lines = []
    if java_home:
        lines.append(f'export JAVA_HOME="{java_home}"')
    if hadoop_home:
        lines.append(f'export HADOOP_HOME="{hadoop_home}"')
    lines.append('export HDFS_NAMENODE_USER=root')
    lines.append('export HDFS_DATANODE_USER=root')
    lines.append('export HDFS_SECONDARYNAMENODE_USER=root')
    lines.append('export YARN_RESOURCEMANAGER_USER=root')
    lines.append('export YARN_NODEMANAGER_USER=root')
    return "\n".join(lines) + "\n"


def _build_xml(properties: Dict[str, str]) -> str:
    """Build a Hadoop XML configuration file from a dict of properties"""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>',
        '<configuration>',
    ]
    for key, value in properties.items():
        lines.append('  <property>')
        lines.append(f'    <name>{key}</name>')
        lines.append(f'    <value>{value}</value>')
        lines.append('  </property>')
    lines.append('</configuration>')
    return "\n".join(lines) + "\n"
