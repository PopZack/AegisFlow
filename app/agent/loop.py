import logging
import uuid

from app.agent.graph.workflow import graph
from app.core.config import settings
from app.core.events import bus
from app.db.database import SessionLocal
from app.db.models import AgentRun, Task, utc_now

logger = logging.getLogger(__name__)


def run_agent(task_id: str, request: str) -> str:
    """运行 Plan-and-Execute 工作流，返回最终报告。"""
    run_id = str(uuid.uuid4())
    bus.publish(task_id, {"type": "task_started", "run_id": run_id, "request": request})
    with SessionLocal() as session:
        session.add(AgentRun(id=run_id, task_id=task_id, model=settings.llm_model))
        session.commit()
    try:
        result = graph.invoke(
            {
                "task_id": task_id,
                "request": request,
                "run_id": run_id,
                "plan": [],
                "step_index": 0,
                "messages": [],
                "evidence": [],
                "report": "",
                "total_tokens": 0,
            },
            config={"configurable": {"thread_id": task_id}},
        )
        report = result["report"]
        _finish(task_id, run_id, result["total_tokens"], report)
        bus.publish(task_id, {"type": "task_completed", "report": report, "total_tokens": result["total_tokens"]})
        return report
    except Exception as e:
        logger.exception("Run %s 执行失败", run_id)
        _fail(task_id, run_id, str(e))
        bus.publish(task_id, {"type": "task_failed", "error": str(e)})
        raise


def _finish(task_id: str, run_id: str, total_tokens: int, report: str) -> None:
    """收尾落库：Run 状态/token、Task 状态/结果/完成时间。"""
    with SessionLocal() as session:
        run = session.get(AgentRun, run_id)
        run.status = "completed"
        run.token_usage = total_tokens
        task = session.get(Task, task_id)
        task.status = "completed"
        task.result = report
        task.finished_at = utc_now()
        session.commit()


def _fail(task_id: str, run_id: str, error: str) -> None:
    """失败落库：Run/Task 标记 failed。"""
    with SessionLocal() as session:
        run = session.get(AgentRun, run_id)
        run.status = "failed"
        task = session.get(Task, task_id)
        task.status = "failed"
        task.result = f"任务执行失败：{error}"
        task.finished_at = utc_now()
        session.commit()
