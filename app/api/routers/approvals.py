from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlalchemy import or_, select, update

from app.agent.loop import resume_agent
from app.api.schemas.approval import ApprovalDecision, ApprovalResponse
from app.db.database import SessionLocal
from app.db.models import AgentRun, Approval, utc_now

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(status: str | None = None):
    """审批列表，可按状态过滤。"""
    with SessionLocal() as session:
        stmt = select(Approval).order_by(Approval.id.desc())
        if status:
            stmt = stmt.where(Approval.status == status)
        return list(session.scalars(stmt))


@router.get("/{approval_id}", response_model=ApprovalResponse)
def get_approval(approval_id: int):
    """审批详情。"""
    with SessionLocal() as session:
        approval = session.get(Approval, approval_id)
        if approval is None:
            raise HTTPException(status_code=404, detail="审批单不存在")
        return approval


@router.post("/{approval_id}/decision", response_model=ApprovalResponse)
def decide_approval(approval_id: int, decision: ApprovalDecision, background: BackgroundTasks):
    """审批决定：approve 或 reject（原子更新防双批）。"""
    if decision.action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action 必须是 approve 或 reject")
    now = utc_now().replace(tzinfo=None)
    new_status = "approved" if decision.action == "approve" else "rejected"
    with SessionLocal() as session:
        result = session.execute(
            update(Approval).where(
                Approval.id == approval_id,
                Approval.status == "pending",
                or_(Approval.expires_at.is_(None), Approval.expires_at > now),
            ).values(status=new_status, decided_at=now)
        )
        session.commit()
        if result.rowcount == 0:
            if session.get(Approval, approval_id) is None:
                raise HTTPException(status_code=404, detail="审批单不存在")
            raise HTTPException(status_code=409, detail="审批单已处理或已过期")
        approval = session.get(Approval, approval_id)
        run = session.get(AgentRun, approval.run_id)
        background.add_task(resume_agent, run.task_id, run.id, new_status)
        return approval
