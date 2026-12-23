import asyncio
import json
import uuid

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse

from app.agent.loop import run_agent
from app.api.schemas.task import TaskCreate, TaskResponse
from app.core.events import bus
from app.db.database import SessionLocal
from app.db.models import Task

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.post("", response_model=TaskResponse, status_code=201)
def create_task(payload: TaskCreate, background: BackgroundTasks) -> TaskResponse:
    task_id = str(uuid.uuid4())
    with SessionLocal() as session:
        session.add(Task(id=task_id, request=payload.request))
        session.commit()
    background.add_task(run_agent, task_id, payload.request)
    return TaskResponse(id=task_id, status="pending", result=None)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str) -> TaskResponse:
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        return TaskResponse(id=task.id, status=task.status, result=task.result)


@router.post("/{task_id}/cancel", response_model=TaskResponse)
def cancel_task(task_id: str):
    """请求取消：置标志，图每步入口检查后安全收口。"""
    with SessionLocal() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")
        task.cancel_requested = True
        session.commit()
    bus.publish(task_id, {"type": "cancel_requested"})
    return TaskResponse(id=task.id, status=task.status, result=task.result)


@router.get("/{task_id}/events")
async def task_events(task_id: str, after: int = 0):
    """SSE 事件流：实时推送任务执行过程，断线用 after 续传。"""

    async def stream():
        index = after
        while True:
            events = bus.get_events(task_id, index)
            for event in events:
                index += 1
                yield f"id: {index}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event.get("type") in ("task_completed", "task_failed"):
                    return
            await asyncio.sleep(0.5)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
