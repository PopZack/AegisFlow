"""AegisFlow Local System MCP Server：把只读工具暴露为标准 MCP 协议（stdio）。"""

from mcp.server.fastmcp import FastMCP

from app.tools import readonly

mcp = FastMCP("aegisflow-local")


@mcp.tool()
def get_system_metrics() -> dict:
    """获取当前系统的 CPU 使用率、内存使用率和操作系统信息。"""
    return readonly.get_system_metrics()


@mcp.tool()
def list_processes(sort_by: str = "cpu", limit: int = 10) -> list[dict]:
    """列出当前运行的进程，可按 CPU 或内存排序，返回前 N 个。"""
    return readonly.list_processes(sort_by=sort_by, limit=limit)


@mcp.tool()
def get_disk_usage(path: str = "C:\\") -> dict:
    """读取指定路径所在磁盘的容量、已用、剩余和使用率，默认 C 盘。"""
    return readonly.get_disk_usage(path=path)


@mcp.tool()
def list_listening_ports() -> list[dict]:
    """列出本机所有监听端口及其对应进程，用于排查端口占用和可疑服务。"""
    return readonly.list_listening_ports()


@mcp.tool()
def inspect_python_env() -> dict:
    """检查当前 Python 环境：版本、解释器路径、是否在虚拟环境中。"""
    return readonly.inspect_python_env()


if __name__ == "__main__":
    mcp.run()
