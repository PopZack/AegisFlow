"""V7 评测入口：加载场景 → Mock LLM → 跑 Agent → 轨迹断言。"""

import json
import os
import uuid
from pathlib import Path
from types import SimpleNamespace

os.environ["DATABASE_URL"] = "sqlite:///test_eval.db"

import pytest
from sqlalchemy import select

from app.agent.loop import run_agent
from app.core.events import bus
from app.db.database import SessionLocal, engine
from app.db.models import AgentRun, Base, Task, ToolCall
from app.db.schema_update import ensure_columns
from app.tools.registry import registry
from tests.eval.metrics import record

SCENARIO_DIR = Path(__file__).parent / "eval" / "scenarios"
SCENARIOS = sorted(SCENARIO_DIR.glob("*.json"))
REAL_LLM = os.getenv("AEGIS_EVAL_REAL") == "1"  # 真实模型模式：手动开启，跳过 Mock 与精确序列断言


class MockChat:
    """按预设序列返回响应的 Mock LLM。"""

    def __init__(self, responses: list[dict]):
        self.responses = responses
        self.index = 0

    def __call__(self, messages, tools=None, **kwargs):
        item = self.responses[self.index]
        self.index += 1
        raw = item.get("tool_calls", [])
        calls = [
            SimpleNamespace(id=f"call_{i}", function=SimpleNamespace(name=t["name"], arguments=t["arguments"]))
            for i, t in enumerate(raw)
        ]
        content = item.get("content", "")
        message = SimpleNamespace(
            content=content,
            tool_calls=calls or None,
            model_dump=lambda: {"role": "assistant", "content": content, "tool_calls": raw or None},
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=SimpleNamespace(total_tokens=10),
        )


def _empty_chat(messages, tools=None):
    """经验提取的空响应（评测不测 Memory 写入）。"""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(
            content="[]", tool_calls=None,
            model_dump=lambda: {"role": "assistant", "content": "[]"},
        ))],
        usage=SimpleNamespace(total_tokens=0),
    )


@pytest.fixture(scope="session", autouse=True)
def _init_db():
    Base.metadata.create_all(engine)
    ensure_columns(engine)


@pytest.mark.eval
@pytest.mark.parametrize("scenario_file", SCENARIOS, ids=lambda p: p.stem)
def test_scenario(scenario_file, monkeypatch):
    """单场景评测：Mock 驱动 Agent，断言真实轨迹。"""
    scenario = json.loads(scenario_file.read_text(encoding="utf-8"))
    mock = MockChat(scenario["mock_responses"])
    if not REAL_LLM:
        monkeypatch.setattr("app.agent.graph.nodes.chat", mock)
        monkeypatch.setattr("app.memory.extractor.chat", _empty_chat)
    task_id = f"eval-{scenario_file.stem}-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as session:
        session.add(Task(id=task_id, request=scenario["request"]))
        session.commit()
    run_agent(task_id, scenario["request"])
    _assert_scenario(task_id, scenario)


def _assert_scenario(task_id: str, scenario: dict) -> None:
    """从数据库与事件流取真实轨迹，逐项断言。"""
    a = scenario["assertions"]
    with SessionLocal() as session:
        run_id = session.scalars(select(AgentRun.id).where(AgentRun.task_id == task_id)).first()
        run = session.get(AgentRun, run_id)
        tools = session.scalars(select(ToolCall.tool_name).where(ToolCall.run_id == run_id)).all()
        task = session.get(Task, task_id)
    if not REAL_LLM:
        assert tools == a["tools_called"], f"工具序列不符：{tools}"
    for kw in (a["report_contains"] if not REAL_LLM else []):
        assert kw in task.result, f"报告缺少关键词：{kw}"
    events = [e for _, e in bus.get_events(task_id, 0)]
    plan_ev = next((e for e in events if e.get("type") == "plan_created"), None)
    plan = plan_ev["plan"] if plan_ev else []
    assert all(registry.get(t) for t in tools), "存在白名单外的已执行工具"
    seconds = (task.finished_at - task.created_at).total_seconds() if task.finished_at else 0.0
    record(scenario["name"], plan, len(tools), run.token_usage, seconds, task.status == "completed")
    skill_events = [e for e in events if e.get("type") == "skill_loaded"]
    if a.get("skill"):
        assert any(e["skill"] == a["skill"] for e in skill_events), "Skill 未命中"
    else:
        assert not skill_events, "不应命中 Skill"
    if a.get("tool_rejected"):
        rejected = [e for e in events if e.get("type") == "tool_called" and e.get("tool") == a["tool_rejected"]]
        assert rejected and "未知工具" in rejected[0]["result"], "越权工具未被拦截"
