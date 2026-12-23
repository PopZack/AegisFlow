import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from app.api.routers import approvals, runs, tasks
from app.core.logging import setup_logging
from app.db.database import SessionLocal, engine
from app.db.models import AgentRun, Base, Task, utc_now
from app.db.schema_update import ensure_columns
from app.mcp.client import discover_and_register
from app.rag.pipeline import import_manuals

setup_logging()


def _cleanup_orphan_runs() -> None:
    """启动时把孤儿 running 的 Run/Task 标 failed（进程被杀无法收口）。"""
    with SessionLocal() as session:
        orphans = session.scalars(select(AgentRun).where(AgentRun.status == "running")).all()
        for run in orphans:
            run.status = "failed"
            task = session.get(Task, run.task_id)
            if task is not None and task.status == "running":
                task.status = "failed"
                task.result = "任务执行失败：服务重启中断"
                task.finished_at = utc_now()
        if orphans:
            session.commit()
            logging.getLogger(__name__).warning("启动清理 %d 个孤儿 running 任务", len(orphans))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    added = ensure_columns(engine)
    if added:
        logging.getLogger(__name__).info("schema: added %s", added)
    _cleanup_orphan_runs()
    import_manuals()
    await discover_and_register()
    yield


app = FastAPI(title="AegisFlow", version="0.1.0", lifespan=lifespan)

app.include_router(tasks.router)
app.include_router(approvals.router)
app.include_router(runs.router)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
