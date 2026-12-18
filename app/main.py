from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routers import approvals, runs, tasks
from app.core.logging import setup_logging
from app.db.database import engine
from app.db.models import Base
from app.mcp.client import discover_and_register
from app.rag.pipeline import import_manuals


setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    import_manuals()
    await discover_and_register()
    yield


app = FastAPI(title="AegisFlow", version="0.1.0", lifespan=lifespan)

app.include_router(tasks.router)
app.include_router(approvals.router)
app.include_router(runs.router)
app.mount("/", StaticFiles(directory="static", html=True), name="static")
