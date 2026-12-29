"""Runtime Runner：图执行的唯一驱动者，对外 start/resume。"""

import logging
import time
import uuid

from langgraph.types import Command

from app.agent import GRAPH_VERSION, PROMPT_VERSION
from app.agent.graph.workflow import graph
from app.agent.runtime.states import (
    AWAITING_APPROVAL,
    CANCELLED,
    COMPLETED,
    FAILED,
    RUNNING,
    change_run,
    change_task,
)
from app.core.config import settings
from app.core.events import bus
from app.core.trace import set_run_id
from app.db.database import SessionLocal
from app.db.models import AgentRun, utc_now
from app.memory.extractor import extract_memories
from app.memory.store import CONFIRM_THRESHOLD, save_memory
from app.rag.embedder import embed

logger = logging.getLogger(__name__)


def start(task_id: str, request: str) -> str:
    """启动一次运行：建 Run、置 running、驱动图到终点。"""
    run_id = str(uuid.uuid4())
    set_run_id(run_id)
    bus.publish(task_id, {"type": "task_started", "run_id": run_id, "request": request})
    with SessionLocal() as session:
        session.add(AgentRun(id=run_id, task_id=task_id, model=settings.llm_model,
                             graph_version=GRAPH_VERSION, prompt_version=PROMPT_VERSION))
        session.commit()
    change_task(task_id, RUNNING)
    return _drive(task_id, run_id, {
        "task_id": task_id,
        "request": request,
        "run_id": run_id,
        "plan": [],
        "step_index": 0,
        "messages": [],
        "evidence": [],
        "report": "",
        "total_tokens": 0,
        "budget_exhausted": False,
        "started_at": time.time(),
        "cancelled": False,
    })


def resume(task_id: str, run_id: str, decision: str) -> None:
    """审批决策后恢复挂起的图。"""
    set_run_id(run_id)
    change_run(run_id, RUNNING, task_id)
    _drive(task_id, run_id, Command(resume=decision))


def _drive(task_id: str, run_id: str, graph_input) -> str:
    """驱动图到终点：暂停标 awaiting_approval，完成收尾，失败标 failed。"""
    config = {"configurable": {"thread_id": task_id}}
    try:
        result = graph.invoke(graph_input, config)
        snapshot = graph.get_state(config)
        if snapshot.next:
            _pause(task_id, run_id, result["total_tokens"])
            return ""
        report = result["report"]
        if result.get("cancelled"):
            _cancel(task_id, run_id, result["total_tokens"], report)
            bus.publish(task_id, {"type": "task_cancelled"})
            return report
        _finish(task_id, run_id, result["total_tokens"], report)
        _save_memories(task_id, run_id, result["request"], report)
        bus.publish(task_id, {"type": "task_completed", "report": report, "total_tokens": result["total_tokens"]})
        return report
    except BaseException as e:
        logger.exception("Run %s 执行失败", run_id)
        _fail(task_id, run_id, str(e))
        bus.publish(task_id, {"type": "task_failed", "error": str(e)})
        raise


def _finish(task_id: str, run_id: str, total_tokens: int, report: str) -> None:
    """收尾落库：Run/Task 走状态机迁移到 completed。"""
    change_run(run_id, COMPLETED, task_id, token_usage=total_tokens)
    change_task(task_id, COMPLETED, result=report, finished_at=utc_now())


def _fail(task_id: str, run_id: str, error: str) -> None:
    """失败落库：Run/Task 走状态机迁移到 failed。"""
    change_run(run_id, FAILED, task_id)
    change_task(task_id, FAILED, result=f"任务执行失败：{error}", finished_at=utc_now())


def _cancel(task_id: str, run_id: str, total_tokens: int, report: str) -> None:
    """取消落库：Run/Task 走状态机迁移到 cancelled。"""
    change_run(run_id, CANCELLED, task_id, token_usage=total_tokens)
    change_task(task_id, CANCELLED, result=report, finished_at=utc_now())


def _pause(task_id: str, run_id: str, total_tokens: int) -> None:
    """暂停落库：Run 走状态机迁移到 awaiting_approval。"""
    change_run(run_id, AWAITING_APPROVAL, task_id, token_usage=total_tokens)


def _save_memories(task_id: str, run_id: str, request: str, report: str) -> None:
    """任务完成后提取并保存可复用经验（失败不阻断，置信度分流两级准入）。"""
    try:
        memories = extract_memories(request, report)
        for mem in memories:
            vector = embed([mem["content"]])[0]
            status = "confirmed" if mem["confidence"] >= CONFIRM_THRESHOLD else "candidate"
            save_memory(task_id, mem["content"], mem["confidence"], vector,
                        status=status, source_run_id=run_id)
        if memories:
            logger.info("Memory 写入 %d 条经验", len(memories))
    except Exception:
        logger.exception("Memory 提取失败，跳过经验保存")
