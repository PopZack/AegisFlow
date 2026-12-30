"""评测汇总：会话结束时打印各场景指标表；单测中把节点的流式调用适配到非流式 Mock。"""

import pytest

from app.agent.graph import nodes
from tests.eval.metrics import summary


@pytest.fixture(autouse=True)
def _chat_stream_via_chat(monkeypatch):
    """单测通过替换 nodes.chat 注入 Mock 模型；这里让 chat_stream 复用同一 Mock，并把 content 一次性回调给 on_delta。"""
    def _chat_stream(messages, tools=None, node="unknown", model=None, on_delta=None):
        response = nodes.chat(messages, tools)
        content = response.choices[0].message.content
        if content and on_delta:
            on_delta(content)
        return response
    monkeypatch.setattr(nodes, "chat_stream", _chat_stream)


def pytest_sessionfinish(session, exitstatus):
    """会话结束打印汇总表（无记录时不输出）。"""
    text = summary()
    if text:
        print("\n" + text)
