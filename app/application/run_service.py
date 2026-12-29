"""应用层：任务用例编排（接收已构造的 Session，返回 ORM 对象；不依赖 FastAPI）。"""

from uuid import uuid4

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.events import bus
from app.db.models import DEFAULT_OWNER, Approval, Task, utc_now


class RunService:
    """任务用例：start / cancel / decide；查询后续批次迁入。"""

    @staticmethod
    def start(session: Session, request: str) -> Task:
        task = Task(id=str(uuid4()), request=request)
        session.add(task)
        session.commit()
        return task

    @staticmethod
    def cancel(session: Session, task: Task) -> Task:
        task.cancel_requested = True
        session.commit()
        bus.publish(task.id, {"type": "cancel_requested"})
        return task

    @staticmethod
    def decide(session: Session, approval_id: int, action: str) -> tuple[object | None, str | None]:
        """审批决定：原子更新防双批；返回 (审批单, 错误码 not_found / conflict / None)。"""
        now = utc_now().replace(tzinfo=None)
        new_status = "approved" if action == "approve" else "rejected"
        result = session.execute(
            update(Approval).where(
                Approval.id == approval_id,
                Approval.owner_id == DEFAULT_OWNER,
                Approval.status == "pending",
                or_(Approval.expires_at.is_(None), Approval.expires_at > now),
            ).values(status=new_status, decided_at=now)
        )
        session.commit()
        if result.rowcount == 0:
            return None, "not_found" if _owned_approval(session, approval_id) is None else "conflict"
        return _owned_approval(session, approval_id), None


def _owned_approval(session: Session, approval_id: int) -> Approval | None:
    """按 owner 取审批单：他人单据视为不存在（越权返回 404 而非 403）。"""
    return session.scalars(select(Approval).where(Approval.id == approval_id, Approval.owner_id == DEFAULT_OWNER)).first()
