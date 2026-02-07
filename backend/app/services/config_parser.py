"""
配置文件解析与生成工具
支持三种格式:
- XML property (Hadoop core-site.xml / HBase hbase-site.xml)
- Properties key=value (Spark spark-defaults.conf / ZK zoo.cfg / Kafka server.properties)
- YAML key: value (Flink flink-conf.yaml)
"""
import re
from xml.etree import ElementTree as ET


# ==================== XML Property Format ====================

def parse_xml_properties(content: str) -> list[dict]:
    """解析 Hadoop/HBase XML property 格式
    <configuration>
      <property><name>key</name><value>val</value></property>
    </configuration>
    """
    results = []
    try:
        root = ET.fromstring(content)
        for prop in root.findall("property"):
            name_el = prop.find("name")
            value_el = prop.find("value")
            desc_el = prop.find("description")
            if name_el is not None and name_el.text:
                results.append({
                    "name": name_el.text.strip(),
                    "value": (value_el.text or "").strip() if value_el is not None else "",
                    "description": (desc_el.text or "").strip() if desc_el is not None else "",
                })
    except ET.ParseError:
        pass
    return results


def generate_xml_properties(properties: list[dict]) -> str:
    """生成 Hadoop/HBase XML property 格式"""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<?xml-stylesheet type="text/xsl" href="configuration.xsl"?>', '<configuration>']
    for p in properties:
        name = p.get("name", "")
        value = p.get("value", "")
        if not name:
            continue
        lines.append("  <property>")
        lines.append(f"    <name>{_xml_escape(name)}</name>")
        lines.append(f"    <value>{_xml_escape(value)}</value>")
        lines.append("  </property>")
    lines.append("</configuration>")
    lines.append("")
    return "\n".join(lines)


def _xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ==================== Properties key=value Format ====================

def parse_properties_file(content: str) -> list[dict]:
    """解析 key=value 格式 (Spark/ZK/Kafka)
    忽略注释行(#)和空行
    """
    results = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        # 支持 key=value 和 key value (空格分隔, Spark 用)
        match = re.match(r'^([^\s=]+)\s*[=\s]\s*(.*)', line)
        if match:
            results.append({
                "name": match.group(1),
                "value": match.group(2),
                "description": "",
            })
    return results


def generate_properties_file(properties: list[dict], separator: str = "=") -> str:
    """生成 key=value 格式
    separator: "=" for ZK/Kafka, " " for Spark spark-defaults.conf
    """
    lines = [f"# Managed by Cluster Deployer"]
    for p in properties:
        name = p.get("name", "")
        value = p.get("value", "")
        if not name:
            continue
        if separator == " ":
            lines.append(f"{name}  {value}")
        else:
            lines.append(f"{name}{separator}{value}")
    lines.append("")
    return "\n".join(lines)


# ==================== YAML key: value Format ====================

def parse_yaml_config(content: str) -> list[dict]:
    """解析 Flink flink-conf.yaml 格式
    简单的 key: value 解析, 忽略注释和空行
    """
    results = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.match(r'^([^:]+):\s*(.*)', line)
        if match:
            results.append({
                "name": match.group(1).strip(),
                "value": match.group(2).strip(),
                "description": "",
            })
    return results


def generate_yaml_config(properties: list[dict]) -> str:
    """生成 Flink YAML 格式"""
    lines = ["# Managed by Cluster Deployer"]
    for p in properties:
        name = p.get("name", "")
        value = p.get("value", "")
        if not name:
            continue
        lines.append(f"{name}: {value}")
    lines.append("")
    return "\n".join(lines)


# ==================== 格式路由 ====================

# 配置文件格式映射
FORMAT_MAP = {
    "core-site.xml": "xml",
    "hdfs-site.xml": "xml",
    "yarn-site.xml": "xml",
    "mapred-site.xml": "xml",
    "hbase-site.xml": "xml",
    "spark-defaults.conf": "properties_space",
    "zoo.cfg": "properties",
    "server.properties": "properties",
    "flink-conf.yaml": "yaml",
}


def parse_config(config_file: str, content: str) -> list[dict]:
    """根据文件名自动选择解析器"""
    fmt = FORMAT_MAP.get(config_file, "properties")
    if fmt == "xml":
        return parse_xml_properties(content)
    elif fmt == "yaml":
        return parse_yaml_config(content)
    else:
        return parse_properties_file(content)


def generate_config(config_file: str, properties: list[dict]) -> str:
    """根据文件名自动选择生成器"""
    fmt = FORMAT_MAP.get(config_file, "properties")
    if fmt == "xml":
        return generate_xml_properties(properties)
    elif fmt == "yaml":
        return generate_yaml_config(properties)
    elif fmt == "properties_space":
        return generate_properties_file(properties, separator=" ")
    else:
        return generate_properties_file(properties, separator="=")
