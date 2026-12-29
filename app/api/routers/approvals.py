from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.loop import resume_agent
from app.api.deps import auth_required
from app.api.schemas.approval import ApprovalDecision, ApprovalResponse
from app.application.run_service import RunService
from app.db.database import get_session
from app.db.models import DEFAULT_OWNER, AgentRun, Approval

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"], dependencies=[auth_required])


@router.get("", response_model=list[ApprovalResponse])
def list_approvals(status: str | None = None, session: Session = Depends(get_session)):
    """审批列表，可按状态过滤。"""
    stmt = select(Approval).where(Approval.owner_id == DEFAULT_OWNER).order_by(Approval.id.desc())
    if status:
        stmt = stmt.where(Approval.status == status)
    return list(session.scalars(stmt))


@router.get("/{approval_id}", response_model=ApprovalResponse)
def get_approval(approval_id: int, session: Session = Depends(get_session)):
    """审批详情。"""
    approval = session.scalars(select(Approval).where(Approval.id == approval_id, Approval.owner_id == DEFAULT_OWNER)).first()
    if approval is None:
        raise HTTPException(status_code=404, detail="审批单不存在")
    return approval


@router.post("/{approval_id}/decision", response_model=ApprovalResponse)
def decide_approval(approval_id: int, decision: ApprovalDecision, background: BackgroundTasks, session: Session = Depends(get_session)):
    """审批决定：approve 或 reject（原子更新防双批）。"""
    if decision.action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action 必须是 approve 或 reject")
    approval, error = RunService.decide(session, approval_id, decision.action)
    if error == "not_found":
        raise HTTPException(status_code=404, detail="审批单不存在")
    if error == "conflict":
        raise HTTPException(status_code=409, detail="审批单已处理或已过期")
    run = session.get(AgentRun, approval.run_id)
    background.add_task(resume_agent, run.task_id, run.id, approval.status)
    return approval
