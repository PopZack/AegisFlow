import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import delete, func, select

from app.api.routers import approvals, runs, system, tasks
from app.core.logging import setup_logging
from app.core.metrics_history import sample_forever
from app.db.database import SessionLocal, engine
from app.db.models import AgentRun, Base, RunEvent, Task, utc_now
from app.db.schema_update import ensure_columns
from app.mcp.client import discover_and_register
from app.rag.pipeline import import_manuals

setup_logging()

STATIC_ROOT = Path("static").resolve()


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


def _cleanup_old_events() -> None:
    """清理事件：7 天前删除 + 单任务超 2000 条兜底。"""
    cutoff = utc_now().replace(tzinfo=None) - timedelta(days=7)
    with SessionLocal() as session:
        session.execute(delete(RunEvent).where(RunEvent.created_at < cutoff))
        over = session.execute(
            select(RunEvent.task_id, func.max(RunEvent.seq).label("max_seq"))
            .group_by(RunEvent.task_id).having(func.max(RunEvent.seq) > 2000)
        ).all()
        for task_id, max_seq in over:
            session.execute(delete(RunEvent).where(RunEvent.task_id == task_id, RunEvent.seq <= max_seq - 2000))
        session.commit()


async def _daily_cleanup() -> None:
    """每日定时清理事件。"""
    while True:
        await asyncio.sleep(86400)
        _cleanup_old_events()


@asynccontextmanager
def _backup_db() -> None:
    """启动时用 VACUUM INTO 备份 SQLite 到 backup/，保留最近 7 份（V9 7.14 第 5 步）。"""
    Path("backup").mkdir(exist_ok=True)
    target = Path("backup") / f"aegisflow-{utc_now():%Y%m%d-%H%M%S}.db"
    with engine.begin() as conn:
        conn.exec_driver_sql(f"VACUUM INTO '{target.as_posix()}'")
    for old in sorted(Path("backup").glob("aegisflow-*.db"))[:-7]:
        old.unlink()


async def lifespan(app: FastAPI):
    _backup_db()
    Base.metadata.create_all(engine)
    added = ensure_columns(engine)
    if added:
        logging.getLogger(__name__).info("schema: added %s", added)
    _cleanup_orphan_runs()
    _cleanup_old_events()
    cleanup = asyncio.create_task(_daily_cleanup())
    metrics = asyncio.create_task(sample_forever())
    import_manuals()
    await discover_and_register()
    try:
        yield
    finally:
        cleanup.cancel()
        metrics.cancel()


app = FastAPI(title="AegisFlow", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router)
app.include_router(approvals.router)
app.include_router(runs.router)
app.include_router(system.router)


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    """SPA 兜底：static 内文件直接返回，否则回 index.html（深链接/刷新）；入口页禁用缓存，避免前端升级后浏览器仍加载旧 JS。"""
    target = (STATIC_ROOT / full_path).resolve()
    if full_path and target.is_relative_to(STATIC_ROOT) and target.is_file():
        return FileResponse(target)
    return FileResponse(STATIC_ROOT / "index.html", headers={"Cache-Control": "no-cache"})
