"""应用层：任务查询用例（列表 / 详情 / 聚合，接收已构造的 Session）。"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DEFAULT_OWNER, AgentRun, Task


def _latest_run_ids(session: Session, task_ids: list[str]) -> dict[str, str]:
    """批量取每任务最新 run_id（V9 8.4：查询时取，不加列）。"""
    if not task_ids:
        return {}
    rows = session.execute(
        select(AgentRun.task_id, AgentRun.id).where(AgentRun.task_id.in_(task_ids))
        .order_by(AgentRun.created_at.desc())
    ).all()
    latest: dict[str, str] = {}
    for task_id, run_id in rows:
        latest.setdefault(task_id, run_id)
    return latest


class TaskQueryService:
    """任务查询用例：list_tasks / get_task；聚合后续批次迁入。"""

    @staticmethod
    def list_tasks(session: Session, status: str | None, limit: int, offset: int):
        stmt = select(Task).where(Task.owner_id == DEFAULT_OWNER).order_by(Task.created_at.desc(), Task.id.desc())
        if status:
            stmt = stmt.where(Task.status == status)
        total = session.scalar(select(func.count()).select_from(stmt.subquery()))
        tasks = session.scalars(stmt.limit(min(limit, 100)).offset(offset)).all()
        return tasks, total, _latest_run_ids(session, [t.id for t in tasks])

    @staticmethod
    def get_task(session: Session, task_id: str) -> tuple[Task | None, str | None]:
        """任务详情：返回 (任务, 最新 run_id)；任务不存在返回 (None, None)。"""
        task = session.scalars(select(Task).where(Task.id == task_id, Task.owner_id == DEFAULT_OWNER)).first()
        if task is None:
            return None, None
        run_id = session.scalar(select(AgentRun.id).where(AgentRun.task_id == task_id).order_by(AgentRun.created_at.desc()).limit(1))
        return task, run_id
