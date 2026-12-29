from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[..., Any]
    is_read_only: bool = True
    risk_level: str = "low"
    args_model: type | None = None


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        if tool.name in self._tools:
            raise ValueError(f"工具已注册: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def validate_args(self, name: str, args: dict[str, Any]) -> str | None:
        """校验工具参数，合法返回 None，否则返回错误信息。"""
        tool = self.get(name)
        if tool is None:
            return f"未知工具: {name}"
        if tool.args_model is None:
            return None
        try:
            tool.args_model(**args)
        except ValidationError as e:
            return str(e)[:500]
        return None

    def list_openai_tools(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in self._tools.values()
        ]


registry = ToolRegistry()
