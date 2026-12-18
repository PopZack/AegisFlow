"""MCP Client：连接本地 MCP Server，发现工具并按白名单注册。"""

import asyncio
import logging
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.config import settings
from app.tools.registry import ToolDefinition, registry

logger = logging.getLogger(__name__)


async def _call_mcp(tool_name: str, kwargs: dict):
    """单次 MCP 工具调用（新开连接）。"""
    params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, kwargs)
            texts = [c.text for c in result.content if hasattr(c, "text")]
            return texts[0] if texts else str(result.content)


def _make_mcp_handler(tool_name: str):
    """构造同步 handler（asyncio.run 包装 async 调用，适配同步 _execute_tool）。"""

    def handler(**kwargs):
        return asyncio.run(_call_mcp(tool_name, kwargs))

    return handler


async def discover_and_register() -> None:
    """连接 MCP Server 发现工具：白名单外的拒绝；已注册的跳过（本地优先）。"""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp_server"],
    )
    rejected = skipped = registered = 0
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            logger.info("MCP 发现 %d 个工具", len(tools))
            for tool in tools:
                if tool.name not in settings.mcp_allowed_tools:
                    logger.warning("MCP 工具 %s 不在白名单，拒绝注册", tool.name)
                    rejected += 1
                elif registry.get(tool.name) is not None:
                    skipped += 1
                else:
                    registry.register(ToolDefinition(
                        name=tool.name,
                        description=tool.description or "",
                        input_schema=tool.inputSchema,
                        handler=_make_mcp_handler(tool.name),
                    ))
                    registered += 1
    logger.info(
        "MCP 发现完成：共 %d，白名单拒绝 %d，跳过已注册 %d，新注册 %d",
        len(tools), rejected, skipped, registered,
    )
