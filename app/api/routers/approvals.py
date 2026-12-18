from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.schemas.approval import ApprovalDecision, ApprovalResponse
from app.db.database import SessionLocal
from app.db.models import Approval, utc_now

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
def decide_approval(approval_id: int, decision: ApprovalDecision):
    """审批决定：approve 或 reject。"""
    if decision.action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action 必须是 approve 或 reject")
    with SessionLocal() as session:
        approval = session.get(Approval, approval_id)
        if approval is None:
            raise HTTPException(status_code=404, detail="审批单不存在")
        if approval.status != "pending":
            raise HTTPException(status_code=400, detail="审批单已处理")
        approval.status = "approved" if decision.action == "approve" else "rejected"
        approval.decided_at = utc_now()
        session.commit()
        session.refresh(approval)
        return approval
