"""任务/运行生命周期状态机：六态迁移表与合法性检查。"""

from app.core.events import bus
from app.db.database import SessionLocal
from app.db.models import AgentRun, Task

PENDING = "pending"
RUNNING = "running"
AWAITING_APPROVAL = "awaiting_approval"
COMPLETED = "completed"
FAILED = "failed"
CANCELLED = "cancelled"

TRANSITIONS: dict[str, set[str]] = {
    PENDING: {RUNNING},
    RUNNING: {AWAITING_APPROVAL, COMPLETED, FAILED, CANCELLED},
    AWAITING_APPROVAL: {RUNNING, CANCELLED},
    COMPLETED: set(),
    FAILED: set(),
    CANCELLED: set(),
}


def can_transition(old: str, new: str) -> bool:
    """检查 old → new 是否为合法迁移，终态无出边。"""
    return new in TRANSITIONS.get(old, set())


class InvalidTransition(Exception):
    """非法状态迁移。"""


def change_run(run_id: str, new_status: str, task_id: str, **fields) -> None:
    """Run 状态迁移统一入口：校验 → 落库 → 推事件。"""
    with SessionLocal() as session:
        run = session.get(AgentRun, run_id)
        if run is None:
            raise ValueError(f"Run 不存在: {run_id}")
        old = run.status
        if not can_transition(old, new_status):
            raise InvalidTransition(f"非法迁移: {old} → {new_status}")
        run.status = new_status
        for key, value in fields.items():
            setattr(run, key, value)
        session.commit()
    bus.publish(task_id, {"type": "state_changed", "entity": "run", "from": old, "to": new_status})


def change_task(task_id: str, new_status: str, **fields) -> None:
    """Task 状态迁移统一入口：校验 → 落库 → 推事件。"""
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise ValueError(f"Task 不存在: {task_id}")
        old = task.status
        if not can_transition(old, new_status):
            raise InvalidTransition(f"非法迁移: {old} → {new_status}")
        task.status = new_status
        for key, value in fields.items():
            setattr(task, key, value)
        session.commit()
    bus.publish(task_id, {"type": "state_changed", "entity": "task", "from": old, "to": new_status})
