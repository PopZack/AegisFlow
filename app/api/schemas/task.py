from datetime import datetime

from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    request: str = Field(min_length=1, max_length=2000)


class TaskResponse(BaseModel):
    id: str
    request: str
    status: str
    result: str | None = None
    run_id: str | None = None
    created_at: datetime
    finished_at: datetime | None = None


class TaskListItem(BaseModel):
    id: str
    request: str
    status: str
    run_id: str | None = None
    created_at: datetime
    finished_at: datetime | None = None


class TaskListResponse(BaseModel):
    items: list[TaskListItem]
    total: int
