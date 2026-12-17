from pydantic import BaseModel, Field


class TaskCreate(BaseModel):
    request: str = Field(min_length=1, max_length=2000)


class TaskResponse(BaseModel):
    id: str
    status: str
    result: str | None = None
