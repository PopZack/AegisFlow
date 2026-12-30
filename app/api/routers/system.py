"""系统概览 API：电脑状态总览（工作台首屏）+ 健康检查。"""

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.metrics_history import history as metrics_history
from app.db.database import get_session
from app.db.models import ManualChunk
from app.tools.readonly import get_disk_usage, get_system_metrics

router = APIRouter(prefix="/api/v1/system", tags=["system"])


@router.get("/healthz")
def healthz(session: Session = Depends(get_session)):
    """健康检查：数据库 / 模型网关连通性 / 索引条数；任一失败返回 503（V9 7.13 第 5 步）。"""
    checks = {"db": "ok", "model": "ok"}
    try:
        session.execute(text("SELECT 1"))
        checks["index_chunks"] = session.scalar(select(func.count()).select_from(ManualChunk))
    except Exception:  # noqa: BLE001  健康检查需把任何库异常转为状态而非 500
        checks["db"] = "error"
    try:
        response = httpx.get(settings.llm_base_url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {settings.llm_api_key}"}, timeout=3)
        checks["model"] = "ok" if response.status_code < 500 else "error"
    except Exception:  # noqa: BLE001  网络任何异常都视为模型不可达
        checks["model"] = "error"
    status = 200 if "error" not in checks.values() else 503
    return JSONResponse(status_code=status, content=checks)


@router.get("/overview")
def get_overview() -> dict:
    """系统概览：CPU/内存 + C 盘容量。"""
    metrics = get_system_metrics()
    disk = get_disk_usage("C:\\")
    return {
        "cpu_percent": metrics["cpu_percent"],
        "memory_percent": metrics["memory_percent"],
        "memory_used_gb": metrics["memory_used_gb"],
        "memory_total_gb": metrics["memory_total_gb"],
        "os": metrics["os"],
        "disk_total_gb": disk["total_gb"],
        "disk_used_gb": disk["used_gb"],
        "disk_free_gb": disk["free_gb"],
        "disk_percent": disk["percent"],
    }


@router.get("/metrics/history")
def get_metrics_history(minutes: int = 30) -> list[dict]:
    """最近 minutes 分钟的 CPU/内存采样点（内存缓冲，上限 30 分钟）。"""
    return metrics_history(max(1, min(minutes, 30)))
