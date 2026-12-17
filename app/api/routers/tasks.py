import uuid

from fastapi import APIRouter, HTTPException

from app.agent.loop import run_agent
from app.api.schemas.task import TaskCreate, TaskResponse
from app.db.database import SessionLocal
from app.db.models import Task

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.post("", response_model=TaskResponse)
def create_task(payload: TaskCreate) -> TaskResponse:
    task_id = str(uuid.uuid4())
    with SessionLocal() as session:
        session.add(Task(id=task_id, request=payload.request))
        session.commit()
    report = run_agent(task_id, payload.request)
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        return TaskResponse(id=task.id, status=task.status, result=task.result)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str) -> TaskResponse:
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        return TaskResponse(id=task.id, status=task.status, result=task.result)
