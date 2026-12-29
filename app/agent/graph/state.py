from typing import Annotated, TypedDict

from langgraph.graph import add_messages


class GraphState(TypedDict):
    """LangGraph 全局状态：贯穿 plan/execute/report 三个节点。"""

    task_id: str
    request: str
    run_id: str
    plan: list[str]
    step_index: int
    messages: Annotated[list, add_messages]
    evidence: list[dict]
    rag_context: list[dict]
    report: str
    total_tokens: int
    budget_exhausted: bool
    started_at: float
    cancelled: bool
