"""兼容层：旧入口保留，逻辑已迁移至 runtime.runner。"""

from app.agent.runtime.runner import resume as _resume
from app.agent.runtime.runner import start as _start


def run_agent(task_id: str, request: str) -> str:
    """运行 Plan-and-Execute 工作流（转调 Runner.start）。"""
    return _start(task_id, request)


def resume_agent(task_id: str, run_id: str, decision: str) -> None:
    """审批决策后恢复（转调 Runner.resume）。"""
    _resume(task_id, run_id, decision)
