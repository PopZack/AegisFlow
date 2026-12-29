"""Memory Extractor：任务完成后从报告提取可复用经验。"""

import json

from app.core.config import settings
from app.llm.provider import chat

EXTRACT_PROMPT = """你是经验提取器。从调查报告中提取可复用的结论性经验。
规则：
1. 只提取已确认的事实性结论（有证据支撑的根因、有效的解决方法）
2. 每条经验必须独立可理解（不依赖原任务上下文）
3. 没有可提取的经验时返回空数组
输出 JSON 数组，每项 {"content": "经验内容", "confidence": 0.0到1.0}，只输出 JSON。"""


def extract_memories(request: str, report: str) -> list[dict]:
    """从任务报告提取经验列表 [{content, confidence}]。"""
    response = chat([
        {"role": "system", "content": EXTRACT_PROMPT},
        {"role": "user", "content": f"任务：{request}\n\n报告：\n{report}"},
    ], node="extract", model=settings.llm_model_light)
    text = response.choices[0].message.content
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        text = text[start:end + 1]
    try:
        data = json.loads(text)
        if isinstance(data, list):
            return [
                {"content": str(item["content"]), "confidence": float(item.get("confidence", 0.5))}
                for item in data if isinstance(item, dict) and "content" in item
            ]
    except (json.JSONDecodeError, KeyError, ValueError):
        pass
    return []
