"""成本治理回归：证据摘要、计价落库、TTL 缓存。"""
import json
import os
import uuid
from datetime import timedelta
from types import SimpleNamespace

os.environ["DATABASE_URL"] = "sqlite:///test_cost.db"

import pytest
from sqlalchemy import select, update

from app.agent.harness.guard import execute
from app.agent.report.summarize import summarize_evidence
from app.core.trace import record_llm_call, set_run_id
from app.db.database import SessionLocal, engine
from app.db.models import Base, LlmCall, ToolCall, utc_now
from app.tools.registry import ToolDefinition, registry


@pytest.fixture(scope="session", autouse=True)
def _init_cost_db():
    Base.metadata.create_all(engine)
    if registry.get("ro_cost_demo") is None:
        registry.register(ToolDefinition(
            name="ro_cost_demo", description="只读演示", input_schema={"type": "object"},
            handler=lambda: {"n": 1}, is_read_only=True, risk_level="low",
        ))


def test_summarize_evidence():
    """关键字段抽取 + 总量截断标注。"""
    ev = [{"tool": "get_disk_usage", "result": json.dumps({"path": "C:\\", "total_gb": 1, "used_gb": 1, "free_gb": 1, "percent": 1, "extra": "x"})}]
    text, compressed = summarize_evidence(ev)
    assert "extra" not in text and "total_gb" in text and not compressed
    big = [{"tool": "safe_demo", "result": json.dumps({"blob": "y" * 2000})}] * 50
    text2, compressed2 = summarize_evidence(big)
    assert len(text2) < 6200 and compressed2 and "已压缩" in text2


def test_llm_call_pricing():
    """record_llm_call 落库 model/price。"""
    run_id = f"cost-run-{uuid.uuid4().hex[:8]}"
    set_run_id(run_id)
    record_llm_call("extract", 10, 100, None, model="glm-4-flash", price=0.005)
    with SessionLocal() as session:
        row = session.scalars(select(LlmCall).where(LlmCall.run_id == run_id)).first()
        assert row.model == "glm-4-flash" and row.price == 0.005


def test_ttl_cache():
    """只读工具 60s 内缓存命中，过期重跑。"""
    run_id = f"ttl-run-{uuid.uuid4().hex[:8]}"
    call = SimpleNamespace(function=SimpleNamespace(name="ro_cost_demo", arguments="{}"))
    _, new1 = execute(run_id, call)
    _, new2 = execute(run_id, call)
    assert new1 and not new2
    with SessionLocal() as session:
        session.execute(update(ToolCall).where(ToolCall.run_id == run_id).values(
            created_at=utc_now().replace(tzinfo=None) - timedelta(seconds=61)))
        session.commit()
    _, new3 = execute(run_id, call)
    assert new3


def test_report_token_reduction():
    """摘要后证据长度较原文降 ≥50%（V9 7.8 验收口径）。"""
    raw = [{"tool": "get_disk_usage", "result": json.dumps({"path": "C:\\", "total_gb": 100, "used_gb": 50, "free_gb": 50, "percent": 50, "verbose_blob": "x" * 3000})}]
    raw_len = len("\n".join(f"- [{e['tool']}] {e['result']}" for e in raw))
    text, _ = summarize_evidence(raw)
    assert len(text) < raw_len * 0.5
