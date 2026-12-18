"""Run 成本报告 API：耗时分解、Token、失败点、成本估算。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import AgentRun, LlmCall, ToolCall

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])


@router.get("/{run_id}")
def get_run_report(run_id: str) -> dict:
    """Run 成本报告：LLM/工具耗时分解、Token、失败点、成本。"""
    with SessionLocal() as session:
        run = session.scalars(select(AgentRun).where(AgentRun.id == run_id)).first()
        if run is None:
            raise HTTPException(status_code=404, detail="Run 不存在")
        llm_calls = session.scalars(select(LlmCall).where(LlmCall.run_id == run_id)).all()
        tool_calls = session.scalars(select(ToolCall).where(ToolCall.run_id == run_id)).all()
    llm_ms = sum(c.duration_ms for c in llm_calls)
    tool_ms = sum(c.duration_ms for c in tool_calls)
    by_node = {}
    for c in llm_calls:
        item = by_node.setdefault(c.node, {"calls": 0, "duration_ms": 0, "tokens": 0})
        item["calls"] += 1
        item["duration_ms"] += c.duration_ms
        item["tokens"] += c.total_tokens
    failures = [
        {"layer": "llm", "node": c.node, "error": c.error}
        for c in llm_calls if c.status == "error"
    ]
    failures += [
        {"layer": "tool", "node": c.tool_name, "error": c.result}
        for c in tool_calls if c.status == "error"
    ]
    llm_tokens = sum(c.total_tokens for c in llm_calls)
    return {
        "run_id": run_id,
        "task_id": run.task_id,
        "model": run.model,
        "status": run.status,
        "llm": {"calls": len(llm_calls), "duration_ms": llm_ms, "tokens": llm_tokens, "by_node": by_node},
        "tools": {"calls": len(tool_calls), "duration_ms": tool_ms},
        "failures": failures,
        "cost_yuan": round(llm_tokens / 1000 * settings.llm_price_per_1k, 4),
    }
