from datetime import datetime

from pydantic import BaseModel


class ApprovalResponse(BaseModel):
    id: int
    run_id: str
    tool_name: str
    args_json: str
    reason: str
    risk: str = "high"
    status: str
    decided_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalDecision(BaseModel):
    action: str
