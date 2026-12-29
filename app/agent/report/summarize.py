"""证据摘要器：按工具类型抽关键字段，控制报告节点输入长度。"""

import json

from app.core.config import settings

MAX_ITEM_CHARS = 800

TOOL_KEYS: dict[str, tuple[str, ...]] = {
    "get_disk_usage": ("path", "total_gb", "used_gb", "free_gb", "percent"),
    "get_system_metrics": ("cpu_percent", "memory_percent", "memory_used_gb", "memory_total_gb", "os"),
    "inspect_python_env": ("python_version", "virtual_env"),
}
TOOL_LIST_LIMITS: dict[str, int] = {
    "list_processes": 10,
    "list_listening_ports": 20,
}


def summarize_evidence(evidence: list[dict]) -> tuple[str, bool]:
    """证据摘要：单条按工具抽关键字段（上限 800 字符），总量超 report_max_chars 时截断并标注。"""
    parts = [f"- [E{i}] [{e['tool']}] {_summarize_one(e['tool'], e['result'])}" for i, e in enumerate(evidence, 1)]
    joined = "\n".join(parts)
    if len(joined) <= settings.report_max_chars:
        return joined, False
    return joined[: settings.report_max_chars] + "\n…（已压缩，完整证据见任务详情）", True


def _summarize_one(tool: str, result: str) -> str:
    """单条证据：按工具类型抽关键字段或截断列表，上限 800 字符。"""
    try:
        data = json.loads(result)
    except json.JSONDecodeError:
        return result[:MAX_ITEM_CHARS]
    if tool in TOOL_KEYS and isinstance(data, dict):
        data = {k: data[k] for k in TOOL_KEYS[tool] if k in data}
    elif tool in TOOL_LIST_LIMITS and isinstance(data, list):
        data = data[: TOOL_LIST_LIMITS[tool]]
    return json.dumps(data, ensure_ascii=False)[:MAX_ITEM_CHARS]
