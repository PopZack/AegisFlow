"""HITL 回归：高风险工具暂停 → 批准/拒绝 → 恢复闭环。"""
import os
import uuid
from types import SimpleNamespace

os.environ["DATABASE_URL"] = "sqlite:///test_hitl.db"

import pytest
from sqlalchemy import select

from app.agent.loop import run_agent
from app.api.routers.approvals import decide_approval
from app.api.schemas.approval import ApprovalDecision
from app.core.events import bus
from app.db.database import SessionLocal, engine
from app.db.models import AgentRun, Approval, Base, Task, ToolCall
from app.tools.registry import ToolDefinition, registry


class MockChat:
    """按预设序列返回响应的 Mock LLM（复制自 test_eval，避免跨文件 URL 顺序陷阱）。"""

    def __init__(self, responses: list[dict]):
        self.responses = responses
        self.index = 0

    def __call__(self, messages, tools=None, **kwargs):
        item = self.responses[self.index]
        self.index += 1
        calls = [
            SimpleNamespace(id=f"call_{i}", function=SimpleNamespace(name=t["name"], arguments=t["arguments"]))
            for i, t in enumerate(item.get("tool_calls", []))
        ]
        message = SimpleNamespace(
            content=item.get("content", ""),
            tool_calls=calls or None,
            model_dump=lambda: {"role": "assistant", "content": item.get("content", "")},
        )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=SimpleNamespace(total_tokens=10))


class _Bg:
    """同步执行后台任务的桩：decide_approval 的 BackgroundTasks 替身。"""

    def add_task(self, func, *args, **kwargs):
        func(*args, **kwargs)


def _register_tools() -> None:
    """注册 HITL 测试工具：高风险 danger_demo、低风险 safe_demo。"""
    if registry.get("danger_demo") is None:
        registry.register(ToolDefinition(
            name="danger_demo", description="高风险演示",
            input_schema={"type": "object"},
            handler=lambda **kw: {"deleted": kw.get("path", "")},
            is_read_only=False, risk_level="high",
        ))
    if registry.get("safe_demo") is None:
        registry.register(ToolDefinition(
            name="safe_demo", description="低风险演示",
            input_schema={"type": "object"},
            handler=lambda **kw: {"note": kw.get("note", "")},
            is_read_only=False, risk_level="low",
        ))


@pytest.fixture(scope="session", autouse=True)
def _init_hitl_db():
    Base.metadata.create_all(engine)
    _register_tools()


def _make_task(request: str) -> str:
    """建测试任务，返回 task_id。"""
    task_id = f"hitl-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as session:
        session.add(Task(id=task_id, request=request))
        session.commit()
    return task_id


def _empty_chat(messages, tools=None):
    """经验提取的空响应（不测 Memory 写入）。"""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content="[]", tool_calls=None,
            model_dump=lambda: {"role": "assistant", "content": "[]"},
        ))],
        usage=SimpleNamespace(total_tokens=0),
    )


def test_approve_flow(monkeypatch):
    """暂停 → 批准 → 放行执行 → 完成。"""
    responses = [
        {"content": '["清理临时文件"]'},
        {"tool_calls": [{"name": "danger_demo", "arguments": '{"path": "C:/tmp/x.log"}'}]},
        {"tool_calls": [{"name": "danger_demo", "arguments": '{"path": "C:/tmp/x.log"}'}]},
        {"content": "步骤完成"},
        {"content": "清理报告：已删除 C:/tmp/x.log"},
    ]
    monkeypatch.setattr("app.agent.graph.nodes.chat", MockChat(responses))
    monkeypatch.setattr("app.memory.extractor.chat", _empty_chat)
    task_id = _make_task("清理 C:/tmp/x.log")
    run_agent(task_id, "清理 C:/tmp/x.log")
    with SessionLocal() as session:
        run = session.scalars(select(AgentRun).where(AgentRun.task_id == task_id)).first()
        approval = session.scalars(select(Approval).where(Approval.run_id == run.id)).first()
        assert run.status == "awaiting_approval" and approval.status == "pending"
    assert any(e.get("type") == "approval_required" for _, e in bus.get_events(task_id, 0))
    with SessionLocal() as session:
        decide_approval(approval.id, ApprovalDecision(action="approve"), _Bg(), session)
    with SessionLocal() as session:
        run = session.get(AgentRun, run.id)
        approval = session.get(Approval, approval.id)
        tools = session.scalars(select(ToolCall.tool_name).where(ToolCall.run_id == run.id)).all()
        assert run.status == "completed" and approval.status == "approved"
        assert tools == ["danger_demo"]
        assert "已删除" in session.get(Task, task_id).result


def test_reject_flow(monkeypatch):
    """暂停 → 拒绝 → 换方法 → 完成。"""
    responses = [
        {"content": '["清理临时文件"]'},
        {"tool_calls": [{"name": "danger_demo", "arguments": '{"path": "C:/tmp/x.log"}'}]},
        {"tool_calls": [{"name": "danger_demo", "arguments": '{"path": "C:/tmp/x.log"}'}]},
        {"tool_calls": [{"name": "safe_demo", "arguments": '{"note": "改用记录方案"}'}]},
        {"content": "步骤完成"},
        {"content": "清理报告：改用记录方案"},
    ]
    monkeypatch.setattr("app.agent.graph.nodes.chat", MockChat(responses))
    monkeypatch.setattr("app.memory.extractor.chat", _empty_chat)
    task_id = _make_task("清理 C:/tmp/x.log")
    run_agent(task_id, "清理 C:/tmp/x.log")
    with SessionLocal() as session:
        run = session.scalars(select(AgentRun).where(AgentRun.task_id == task_id)).first()
        approval = session.scalars(select(Approval).where(Approval.run_id == run.id)).first()
        assert run.status == "awaiting_approval" and approval.status == "pending"
    with SessionLocal() as session:
        decide_approval(approval.id, ApprovalDecision(action="reject"), _Bg(), session)
    with SessionLocal() as session:
        run = session.get(AgentRun, run.id)
        approval = session.get(Approval, approval.id)
        tools = session.scalars(select(ToolCall.tool_name).where(ToolCall.run_id == run.id)).all()
        assert run.status == "completed" and approval.status == "rejected"
        assert tools == ["safe_demo"]
        assert "记录方案" in session.get(Task, task_id).result
