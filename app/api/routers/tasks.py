import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.loop import run_agent
from app.api.deps import auth_required
from app.api.schemas.task import (
    TaskCreate,
    TaskListItem,
    TaskListResponse,
    TaskResponse,
)
from app.application.run_service import RunService
from app.application.task_query_service import TaskQueryService
from app.core.events import bus
from app.db.database import get_session
from app.db.models import DEFAULT_OWNER, Task

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"], dependencies=[auth_required])


@router.get("", response_model=TaskListResponse)
def list_tasks(status: str | None = None, limit: int = 20, offset: int = 0, session: Session = Depends(get_session)):
    """任务列表：status 过滤，created_at DESC，附最新 run_id（request 截 120）。"""
    tasks, total, run_ids = TaskQueryService.list_tasks(session, status, limit, offset)
    return TaskListResponse(items=[
        TaskListItem(id=t.id, request=t.request[:120], status=t.status, run_id=run_ids.get(t.id),
                     created_at=t.created_at, finished_at=t.finished_at)
        for t in tasks
    ], total=total)


@router.post("", response_model=TaskResponse, status_code=201)
def create_task(payload: TaskCreate, background: BackgroundTasks, session: Session = Depends(get_session)) -> TaskResponse:
    task = RunService.start(session, payload.request)
    background.add_task(run_agent, task.id, payload.request)
    return TaskResponse(id=task.id, request=task.request, status=task.status, result=None,
                        run_id=None, created_at=task.created_at, finished_at=None)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: str, session: Session = Depends(get_session)) -> TaskResponse:
    task, run_id = TaskQueryService.get_task(session, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return TaskResponse(id=task.id, request=task.request, status=task.status, result=task.result,
                        run_id=run_id, created_at=task.created_at, finished_at=task.finished_at)


@router.post("/{task_id}/cancel", response_model=TaskResponse)
def cancel_task(task_id: str, session: Session = Depends(get_session)):
    """请求取消：置标志，图每步入口检查后安全收口。"""
    task = session.scalars(select(Task).where(Task.id == task_id, Task.owner_id == DEFAULT_OWNER)).first()
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    task = RunService.cancel(session, task)
    return TaskResponse(id=task.id, request=task.request, status=task.status, result=task.result,
                        run_id=None, created_at=task.created_at, finished_at=task.finished_at)


@router.get("/{task_id}/events")
async def task_events(request: Request, task_id: str, after: int = 0):
    """SSE 事件流：seq 续传，Last-Event-ID 优先，15s 心跳。"""
    last_id = request.headers.get("Last-Event-ID", "")
    seq = int(last_id) if last_id.isdigit() else after

    async def stream():
        nonlocal seq
        idle = 0.0
        while True:
            events = bus.get_events(task_id, seq)
            if events:
                idle = 0.0
                for item_seq, event in events:
                    seq = item_seq
                    yield f"id: {seq}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                    if event.get("type") in ("task_completed", "task_failed", "task_cancelled"):
                        return
            else:
                idle += 0.25
                if idle >= 15:
                    yield ": keepalive\n\n"
                    idle = 0.0
            await asyncio.sleep(0.25)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
