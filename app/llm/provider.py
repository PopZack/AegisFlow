"""LLM Provider：OpenAI 兼容调用，含重试与 Trace 记录。"""

import logging
import time

from openai import OpenAI

from app.core.config import settings
from app.core.trace import record_llm_call

logger = logging.getLogger(__name__)

client = OpenAI(
    api_key=settings.llm_api_key,
    base_url=settings.llm_base_url,
)

RETRY_DELAYS = [1, 2, 4]


def chat(messages: list[dict], tools: list[dict] | None = None, node: str = "unknown", model: str | None = None):
    """调用 LLM：网络/5xx 错误指数退避重试，成功失败均记录 Trace（按实际模型计价）。"""
    start = time.perf_counter()
    last_error = None
    model_name = model or settings.llm_model
    for delay in [0] + RETRY_DELAYS:
        if delay:
            time.sleep(delay)
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=messages,
                tools=tools,
                tool_choice="auto" if tools else None,
            )
            price_per_1k = settings.llm_price_light_per_1k if model_name == settings.llm_model_light else settings.llm_price_per_1k
            record_llm_call(node, int((time.perf_counter() - start) * 1000), response.usage.total_tokens, None,
                            model=model_name, price=round(response.usage.total_tokens / 1000 * price_per_1k, 6))
            return response
        except Exception as e:
            last_error = str(e)
            status = getattr(e, "status_code", None)
            if status is not None and status < 500:
                raise
            logger.warning("LLM 调用失败（node=%s），将重试：%s", node, e)
    record_llm_call(node, int((time.perf_counter() - start) * 1000), 0, last_error)
    raise RuntimeError(f"LLM 调用重试 {len(RETRY_DELAYS)} 次后仍失败：{last_error}")
