import os
import platform
import sys

import psutil

from app.tools.registry import ToolDefinition, registry


def get_system_metrics() -> dict:
    mem = psutil.virtual_memory()
    return {
        "cpu_percent": psutil.cpu_percent(interval=1),
        "memory_percent": mem.percent,
        "memory_used_gb": round(mem.used / 1024**3, 2),
        "memory_total_gb": round(mem.total / 1024**3, 2),
        "os": f"{platform.system()} {platform.release()}",
    }


def list_processes(sort_by: str = "cpu", limit: int = 10) -> list[dict]:
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        procs.append(p.info)
    key = "cpu_percent" if sort_by == "cpu" else "memory_percent"
    procs.sort(key=lambda x: x.get(key) or 0, reverse=True)
    return procs[:limit]


def get_disk_usage(path: str = "C:\\") -> dict:
    du = psutil.disk_usage(path)
    return {
        "path": path,
        "total_gb": round(du.total / 1024**3, 2),
        "used_gb": round(du.used / 1024**3, 2),
        "free_gb": round(du.free / 1024**3, 2),
        "percent": du.percent,
    }


def list_listening_ports() -> list[dict]:
    ports = []
    for c in psutil.net_connections(kind="inet"):
        if c.status == psutil.CONN_LISTEN:
            try:
                name = psutil.Process(c.pid).name() if c.pid else ""
            except psutil.NoSuchProcess:
                name = ""
            ports.append({"port": c.laddr.port, "pid": c.pid, "process": name})
    return ports


def inspect_python_env() -> dict:
    return {
        "python_version": platform.python_version(),
        "executable": sys.executable,
        "virtual_env": os.environ.get("VIRTUAL_ENV", ""),
    }


registry.register(ToolDefinition(
    name="get_system_metrics",
    description="获取当前系统的 CPU 使用率、内存使用率和操作系统信息",
    input_schema={},
    handler=get_system_metrics,
))

registry.register(ToolDefinition(
    name="list_processes",
    description="列出当前运行的进程，可按 CPU 或内存排序，返回前 N 个",
    input_schema={
        "type": "object",
        "properties": {
            "sort_by": {"type": "string", "enum": ["cpu", "memory"]},
            "limit": {"type": "integer"},
        },
    },
    handler=list_processes,
))

registry.register(ToolDefinition(
    name="get_disk_usage",
    description="读取指定路径所在磁盘的容量、已用、剩余和使用率，默认 C 盘",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string"},
        },
    },
    handler=get_disk_usage,
))

registry.register(ToolDefinition(
    name="list_listening_ports",
    description="列出本机所有监听端口及其对应进程，用于排查端口占用和可疑服务",
    input_schema={},
    handler=list_listening_ports,
))

registry.register(ToolDefinition(
    name="inspect_python_env",
    description="检查当前 Python 环境：版本、解释器路径、是否在虚拟环境中",
    input_schema={},
    handler=inspect_python_env,
))



