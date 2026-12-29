"""Trace：contextvars 传 run_id，LLM 调用自动记录轨迹。"""

from contextvars import ContextVar

from app.db.database import SessionLocal
from app.db.models import LlmCall

_current_run_id: ContextVar[str] = ContextVar("current_run_id", default="")


def set_run_id(run_id: str) -> None:
    """run_agent 入口设置当前 Run ID。"""
    _current_run_id.set(run_id)


def get_run_id() -> str:
    """读取当前 Run ID（空串表示无运行上下文）。"""
    return _current_run_id.get()


def record_llm_call(node: str, duration_ms: int, total_tokens: int, error: str | None,
                    model: str = "", price: float = 0.0) -> None:
    """记录一次 LLM 调用轨迹（run_id 为空则跳过——测试/独立调用场景）。"""
    run_id = _current_run_id.get()
    if not run_id:
        return
    with SessionLocal() as session:
        session.add(LlmCall(
            run_id=run_id,
            node=node,
            duration_ms=duration_ms,
            total_tokens=total_tokens,
            status="error" if error else "ok",
            error=error,
            model=model,
            price=price,
        ))
        session.commit()
