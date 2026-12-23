import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from app.agent.graph.nodes import execute_node, plan_node, report_node
from app.agent.graph.state import GraphState


def _route(state: GraphState) -> str:
    """条件路由：预算耗尽 → report，计划未完 → execute，全部完成 → report。"""
    if state.get("budget_exhausted") or state.get("cancelled"):
        return "report"
    if state["step_index"] < len(state["plan"]):
        return "execute"
    return "report"


def build_graph():
    """组装 Plan-and-Execute 工作流并挂 SQLite Checkpoint。"""
    builder = StateGraph(GraphState)
    builder.add_node("plan", plan_node)
    builder.add_node("execute", execute_node)
    builder.add_node("report", report_node)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "execute")
    builder.add_conditional_edges("execute", _route)
    builder.add_edge("report", END)
    saver = SqliteSaver(sqlite3.connect("checkpoints.db", check_same_thread=False))
    saver.setup()
    return builder.compile(checkpointer=saver)


graph = build_graph()
