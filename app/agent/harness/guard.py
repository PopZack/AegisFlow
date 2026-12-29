"""工具执行唯一入口：校验、分级、预算、审批、去重、超时、审计。"""

import hashlib
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from app.agent.harness.policy import resolve_policy
from app.core.config import settings
from app.core.redact import redact
from app.db.database import SessionLocal
from app.db.models import Approval, Evidence, ToolCall, utc_now
from app.tools.registry import registry

logger = logging.getLogger(__name__)


@dataclass
class ToolResult:
    """结构化执行结果：成功给 output，失败给 code + error。"""

    ok: bool
    output: str = ""
    error: str = ""
    code: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


def execute(run_id: str, tool_call: Any) -> tuple[str, bool]:
    """执行一次工具调用，返回 (结果JSON, 是否真实执行)。"""
    result = _run_guarded(run_id, tool_call)
    if not result.ok:
        return json.dumps({"error": result.error, "code": result.code}, ensure_ascii=False), False
    return result.output, "cached" not in result.payload


def _run_guarded(run_id: str, tool_call: Any) -> ToolResult:
    """按固定顺序执行治理步骤，任一步失败即返回。"""
    name = tool_call.function.name
    args = json.loads(tool_call.function.arguments)
    tool = registry.get(name)
    if tool is None:
        return ToolResult(ok=False, code="unknown_tool", error=f"未知工具: {name}")
    if error := registry.validate_args(name, args):
        return ToolResult(ok=False, code="invalid_args", error=f"参数校验失败: {error}")
    policy = resolve_policy(tool)
    if policy.needs_approval:
        blocked = _ensure_approval(run_id, name, tool_call.function.arguments)
        if blocked is not None:
            return blocked
    fingerprint = hashlib.sha256(f"{name}:{tool_call.function.arguments}".encode()).hexdigest()
    with SessionLocal() as session:
        cached = session.execute(select(ToolCall).where(
            ToolCall.run_id == run_id,
            ToolCall.fingerprint == fingerprint,
            ToolCall.status == "ok",
        ).order_by(ToolCall.id.desc()).limit(1)).scalar_one_or_none()
        if cached is not None and tool.is_read_only:
            age = (utc_now().replace(tzinfo=None) - cached.created_at).total_seconds()
            if age > settings.tool_cache_ttl_seconds:
                cached = None
    if cached is not None:
        logger.info("工具 %s 指纹重复，返回缓存结果", name)
        return ToolResult(ok=True, output=cached.result, payload={"cached": True})
    start = time.perf_counter()
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(tool.handler, **args)
    try:
        data = future.result(timeout=policy.timeout_seconds)
        status = "ok"
    except FuturesTimeout:
        data = {"error": f"工具执行超时（{policy.timeout_seconds}s）"}
        status = "timeout"
    except Exception as e:  # noqa: BLE001  工具任意异常统一转结构化错误，不能让 Run 崩溃
        data = {"error": str(e)}
        status = "error"
    finally:
        pool.shutdown(wait=False)
    duration_ms = int((time.perf_counter() - start) * 1000)
    result_json = json.dumps(data, ensure_ascii=False, default=str)
    with SessionLocal() as session:
        session.add(ToolCall(
            run_id=run_id,
            tool_name=name,
            args_json=redact(tool_call.function.arguments),
            status=status,
            result=result_json,
            duration_ms=duration_ms,
            fingerprint=fingerprint,
        ))
        if status == "ok":
            session.add(Evidence(run_id=run_id, source=name, content=result_json))
        session.commit()
    logger.info("工具 %s 执行 %s，耗时 %dms", name, status, duration_ms)
    return ToolResult(
        ok=status == "ok",
        output=result_json,
        error="" if status == "ok" else data["error"],
        code="" if status == "ok" else f"tool_{status}",
    )


def _ensure_approval(run_id: str, name: str, args_json: str) -> ToolResult | None:
    """R2 工具：同参数已批准且未过期则放行，否则确保有 pending 单。"""
    args_hash = hashlib.sha256(f"{name}:{args_json}".encode()).hexdigest()
    now = utc_now().replace(tzinfo=None)
    with SessionLocal() as session:
        row = session.execute(
            select(Approval).where(
                Approval.run_id == run_id,
                Approval.tool_name == name,
                Approval.args_hash == args_hash,
            ).order_by(Approval.id.desc()).limit(1)
        ).scalar_one_or_none()
        if row is not None and row.status == "approved" and (row.expires_at is None or row.expires_at > now):
            return None
        if row is not None and row.status == "rejected":
            return ToolResult(ok=False, code="approval_rejected", error=f"人工已拒绝工具 {name}")
        if row is not None and row.status == "pending" and row.expires_at and row.expires_at <= now:
            row.status = "expired"
        if row is None or row.status != "pending":
            session.add(Approval(run_id=run_id, tool_name=name, args_json=args_json,
                                 args_hash=args_hash, expires_at=now + timedelta(minutes=30),
                                 reason=f"任务需要调用高风险工具 {name}"))
            session.commit()
        return ToolResult(ok=False, code="needs_approval", error=f"高风险工具 {name} 等待人工审批")