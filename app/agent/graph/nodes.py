import json
import logging
import time

from langgraph.types import interrupt

from app.agent.graph.state import GraphState
from app.agent.harness.guard import execute
from app.agent.prompts import PLAN_PROMPT, REPORT_PROMPT, SYSTEM_PROMPT
from app.core.config import settings
from app.core.events import bus
from app.db.database import SessionLocal
from app.db.models import Task
from app.llm.provider import chat
from app.memory.store import recall
from app.rag.embedder import embed
from app.rag.store import search
from app.skills import match_skill
from app.tools.registry import registry

logger = logging.getLogger(__name__)


def plan_node(state: GraphState) -> dict:
    """规划节点：LLM 根据任务生成调查计划。"""
    skill = match_skill(state["request"])
    skill_hint = f"\n领域经验：{skill.prompt}" if skill else ""
    if skill:
        logger.info("命中场景 Skill：%s", skill.name)
        bus.publish(state["task_id"], {"type": "skill_loaded", "skill": skill.name})
    rag_hint = mem_hint = ""
    try:
        query_vec = embed([state["request"]])[0]
        chunks = search(query_vec)
        if chunks:
            refs = "\n".join(f"- [{c['title']}] {c['content']}" for c in chunks)
            rag_hint = f"\n参考手册（按相关度排序）：\n{refs}"
        memories = recall(query_vec)
        if memories:
            mems = "\n".join(f"- {m['content']}（置信度 {m['confidence']}）" for m in memories)
            mem_hint = f"\n历史经验：\n{mems}"
        bus.publish(state["task_id"], {"type": "knowledge_loaded", "chunks": len(chunks), "memories": len(memories)})
    except Exception:
        logger.warning("RAG/Memory 检索失败，跳过知识注入")
    response = chat(
        [
            {"role": "system", "content": PLAN_PROMPT + skill_hint + rag_hint + mem_hint},
            {"role": "user", "content": state["request"]},
        ], node="plan",
    )
    plan = _parse_plan(response.choices[0].message.content)[: settings.agent_max_steps]
    bus.publish(state["task_id"], {"type": "plan_created", "plan": plan})
    return {
        "plan": plan,
        "total_tokens": state["total_tokens"] + response.usage.total_tokens,
        "messages": [
            {"role": "assistant", "content": "调查计划：" + json.dumps(plan, ensure_ascii=False)},
        ],
    }


def execute_node(state: GraphState) -> dict:
    """执行节点：执行当前计划步骤，受限 ReAct 调工具。"""
    with SessionLocal() as session:
        task = session.get(Task, state["task_id"])
        if task is not None and task.cancel_requested:
            return {"cancelled": True}
    elapsed = time.time() - state["started_at"]
    if state["total_tokens"] >= settings.token_budget or elapsed > settings.agent_max_seconds:
        logger.warning("预算耗尽：token=%d，耗时=%.0fs", state["total_tokens"], elapsed)
        bus.publish(state["task_id"], {"type": "budget_exhausted", "tokens": state["total_tokens"], "seconds": elapsed})
        return {"budget_exhausted": True}
    step = state["plan"][state["step_index"]]
    bus.publish(state["task_id"], {"type": "step_started", "step": step, "step_index": state["step_index"]})
    tools = registry.list_openai_tools()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"执行调查步骤：{step}"},
    ]
    evidence = list(state["evidence"])
    total_tokens = state["total_tokens"]
    for _ in range(settings.agent_max_calls_per_step):
        if total_tokens >= settings.token_budget:
            break
        response = chat(messages, tools, node="execute")
        total_tokens += response.usage.total_tokens
        message = response.choices[0].message
        if not message.tool_calls:
            break
        messages.append(message.model_dump())
        new_evidence = 0
        rejected = False
        for tool_call in message.tool_calls:
            result, is_new = _execute_tool(state["run_id"], tool_call)
            parsed = json.loads(result)
            if isinstance(parsed, dict) and parsed.get("code") == "needs_approval":
                bus.publish(state["task_id"], {
                    "type": "approval_required",
                    "tool": tool_call.function.name,
                    "args": tool_call.function.arguments,
                })
                decision = interrupt({"tool": tool_call.function.name, "args": tool_call.function.arguments})
                if decision != "approved":
                    result = json.dumps({"error": "人工审批拒绝该工具调用", "code": "approval_rejected"}, ensure_ascii=False)
                    rejected = True
            if isinstance(parsed, dict) and parsed.get("code") == "approval_rejected":
                rejected = True
            bus.publish(state["task_id"], {
                "type": "tool_called",
                "tool": tool_call.function.name,
                "args": tool_call.function.arguments,
                "result": result[:2000],
                "is_new": is_new,
            })
            if is_new:
                evidence.append({"step": step, "tool": tool_call.function.name, "result": result})
                new_evidence += 1
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )
        if new_evidence == 0 and not rejected:
            break
    return {
        "step_index": state["step_index"] + 1,
        "evidence": evidence,
        "total_tokens": total_tokens,
    }


def report_node(state: GraphState) -> dict:
    """报告节点：基于全部证据生成最终报告；预算耗尽时降级拼接。"""
    evidence_text = "\n".join(
        f"- [{e['tool']}] {e['result']}" for e in state["evidence"]
    )
    if state.get("cancelled"):
        report = f"【因用户取消终止】已采集证据如下：\n{evidence_text or '（无证据）'}"
        return {"report": report, "total_tokens": state["total_tokens"]}
    if state.get("budget_exhausted") or state["total_tokens"] >= settings.token_budget:
        report = f"【因预算终止】已采集证据如下：\n{evidence_text or '（无证据）'}"
        return {"report": report, "total_tokens": state["total_tokens"]}
    response = chat(
        [
            {"role": "system", "content": REPORT_PROMPT},
            {
                "role": "user",
                "content": f"任务：{state['request']}\n\n调查证据：\n{evidence_text}",
            },
        ], node="report",
    )
    return {
        "report": response.choices[0].message.content,
        "total_tokens": state["total_tokens"] + response.usage.total_tokens,
    }


def _execute_tool(run_id: str, tool_call) -> tuple[str, bool]:
    """执行工具并落库（委派给 harness.guard 单一入口）。"""
    return execute(run_id, tool_call)


def _parse_plan(text: str) -> list[str]:
    """解析 LLM 输出的计划 JSON，失败时返回单步兜底计划。"""
    try:
        plan = json.loads(text)
        if isinstance(plan, list) and plan and all(isinstance(s, str) for s in plan):
            return plan
    except json.JSONDecodeError:
        pass
    return ["调查任务相关系统信息并汇总"]

