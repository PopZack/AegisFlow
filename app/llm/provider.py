"""LLM Provider：OpenAI 兼容调用，含重试与 Trace 记录。"""

import logging
import time
from types import SimpleNamespace

from openai import OpenAI
from openai.types.chat import ChatCompletionMessage, ChatCompletionMessageToolCall
from openai.types.chat.chat_completion_message_tool_call import Function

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


def chat_stream(messages: list[dict], tools: list[dict] | None = None, node: str = "unknown", model: str | None = None, on_delta=None):
    """流式调用 LLM：逐 chunk 回调文本增量 on_delta，同时累积 tool_calls 与 usage；返回与 chat() 同构的结果。
    已收到增量后不再重试（避免重复输出）；网关未返回 usage 时按字数估算。"""
    start = time.perf_counter()
    last_error = None
    model_name = model or settings.llm_model
    price_per_1k = settings.llm_price_light_per_1k if model_name == settings.llm_model_light else settings.llm_price_per_1k
    for delay in [0] + RETRY_DELAYS:
        if delay:
            time.sleep(delay)
        parts: list[str] = []
        calls: dict[int, dict] = {}
        usage = None
        try:
            stream = client.chat.completions.create(
                model=model_name,
                messages=messages,
                tools=tools,
                tool_choice="auto" if tools else None,
                stream=True,
            )
            for chunk in stream:
                if chunk.usage:
                    usage = chunk.usage
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    parts.append(delta.content)
                    if on_delta:
                        on_delta(delta.content)
                for tc in delta.tool_calls or []:
                    acc = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                    acc["id"] = tc.id or acc["id"]
                    acc["name"] += tc.function.name or "" if tc.function else ""
                    acc["arguments"] += tc.function.arguments or "" if tc.function else ""
            text = "".join(parts)
            if usage is None:
                prompt_chars = sum(len(str(m.get("content") or "")) for m in messages)
                usage = SimpleNamespace(total_tokens=max(1, (prompt_chars + len(text)) // 2))
            record_llm_call(node, int((time.perf_counter() - start) * 1000), usage.total_tokens, None,
                            model=model_name, price=round(usage.total_tokens / 1000 * price_per_1k, 6))
            tool_calls = [ChatCompletionMessageToolCall(id=c["id"], type="function", function=Function(name=c["name"], arguments=c["arguments"]))
                          for c in (calls[k] for k in sorted(calls))]
            message = ChatCompletionMessage(role="assistant", content=text or None, tool_calls=tool_calls or None)
            return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)
        except Exception as e:
            last_error = str(e)
            status = getattr(e, "status_code", None)
            if (status is not None and status < 500) or parts or calls:
                record_llm_call(node, int((time.perf_counter() - start) * 1000), 0, last_error)
                raise
            logger.warning("LLM 流式调用失败（node=%s），将重试：%s", node, e)
    record_llm_call(node, int((time.perf_counter() - start) * 1000), 0, last_error)
    raise RuntimeError(f"LLM 流式调用失败：{last_error}")
