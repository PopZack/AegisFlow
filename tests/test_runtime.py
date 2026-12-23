"""Runtime 回归：预算收口、取消链路、非法迁移。"""
import os
import uuid
from types import SimpleNamespace

os.environ["DATABASE_URL"] = "sqlite:///test_runtime.db"

import pytest
from sqlalchemy import select

from app.agent.loop import run_agent
from app.agent.runtime.states import InvalidTransition, change_run
from app.core.config import settings
from app.core.events import bus
from app.db.database import SessionLocal, engine
from app.db.models import AgentRun, Base, Task


def _plan_chat(messages, tools=None, **kwargs):
    """只返回单步计划的 Mock LLM。"""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content='["调查系统"]', tool_calls=None,
            model_dump=lambda: {"role": "assistant", "content": '["调查系统"]'},
        ))],
        usage=SimpleNamespace(total_tokens=10),
    )


@pytest.fixture(scope="session", autouse=True)
def _init_runtime_db():
    Base.metadata.create_all(engine)


def _make_task(request: str) -> str:
    """建测试任务，返回 task_id。"""
    task_id = f"rt-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as session:
        session.add(Task(id=task_id, request=request))
        session.commit()
    return task_id


def test_budget_exhausted(monkeypatch):
    """agent_max_seconds 调 0 → 安全收口，报告标注因预算终止。"""
    monkeypatch.setattr(settings, "agent_max_seconds", 0)
    monkeypatch.setattr("app.agent.graph.nodes.chat", _plan_chat)
    monkeypatch.setattr("app.memory.extractor.chat", _plan_chat)
    task_id = _make_task("调查系统")
    run_agent(task_id, "调查系统")
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        assert task.status == "completed"
        assert "因预算终止" in task.result
    assert any(e.get("type") == "budget_exhausted" for e in bus.get_events(task_id, 0))


def test_cancel_flow(monkeypatch):
    """前置取消标志 → 图入口检查 → cancelled 状态 + 因用户取消终止报告。"""
    monkeypatch.setattr("app.agent.graph.nodes.chat", _plan_chat)
    monkeypatch.setattr("app.memory.extractor.chat", _plan_chat)
    task_id = _make_task("调查系统")
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        task.cancel_requested = True
        session.commit()
    run_agent(task_id, "调查系统")
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        assert task.status == "cancelled"
        assert "因用户取消终止" in task.result
    assert any(e.get("type") == "task_cancelled" for e in bus.get_events(task_id, 0))


def test_invalid_transition():
    """终态 run 不允许再迁移：change_run 抛 InvalidTransition。"""
    task_id = _make_task("调查系统")
    run_id = f"rt-run-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as session:
        session.add(AgentRun(id=run_id, task_id=task_id, model="m", status="completed"))
        session.commit()
    try:
        change_run(run_id, "running", task_id)
        raise AssertionError("非法迁移未被拦截")
    except InvalidTransition:
        pass
