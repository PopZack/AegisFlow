import hashlib
import json
import logging
import time

from sqlalchemy import select

from app.agent.graph.state import GraphState
from app.agent.prompts import PLAN_PROMPT, REPORT_PROMPT, SYSTEM_PROMPT
from app.core.config import settings
from app.core.events import bus
from app.db.database import SessionLocal
from app.db.models import Approval, Evidence, ToolCall
from app.llm.provider import chat
from app.memory.store import recall
from app.rag.embedder import embed
from app.rag.store import search
from app.skills import match_skill
from app.tools.registry import registry

logger = logging.getLogger(__name__)

MAX_CALLS_PER_STEP = 3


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
    plan = _parse_plan(response.choices[0].message.content)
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
    step = state["plan"][state["step_index"]]
    bus.publish(state["task_id"], {"type": "step_started", "step": step, "step_index": state["step_index"]})
    tools = registry.list_openai_tools()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"执行调查步骤：{step}"},
    ]
    evidence = list(state["evidence"])
    total_tokens = state["total_tokens"]
    for _ in range(MAX_CALLS_PER_STEP):
        if total_tokens >= settings.token_budget:
            break
        response = chat(messages, tools, node="execute")
        total_tokens += response.usage.total_tokens
        message = response.choices[0].message
        if not message.tool_calls:
            break
        messages.append(message.model_dump())
        new_evidence = 0
        for tool_call in message.tool_calls:
            result, is_new = _execute_tool(state["run_id"], tool_call)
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
        if new_evidence == 0:
            break
    return {
        "step_index": state["step_index"] + 1,
        "evidence": evidence,
        "total_tokens": total_tokens,
    }


def report_node(state: GraphState) -> dict:
    """报告节点：基于全部证据生成最终报告。"""
    evidence_text = "\n".join(
        f"- [{e['tool']}] {e['result']}" for e in state["evidence"]
    )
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
    """执行工具并落库，返回 (结果JSON, 是否新执行)。"""
    name = tool_call.function.name
    args = json.loads(tool_call.function.arguments)
    tool = registry.get(name)
    if tool is None:
        return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False), False
    error = registry.validate_args(name, args)
    if error:
        return json.dumps({"error": f"参数校验失败: {error}"}, ensure_ascii=False), False
    if tool.risk_level == "high":
        with SessionLocal() as session:
            approved = session.execute(
                select(Approval).where(
                    Approval.run_id == run_id,
                    Approval.tool_name == name,
                    Approval.status == "approved",
                )
            ).scalar_one_or_none()
            if approved is None:
                pending = session.execute(
                    select(Approval).where(
                        Approval.run_id == run_id,
                        Approval.tool_name == name,
                        Approval.status == "pending",
                    )
                ).scalar_one_or_none()
                if pending is None:
                    session.add(
                        Approval(
                            run_id=run_id,
                            tool_name=name,
                            args_json=tool_call.function.arguments,
                            reason=f"任务需要调用高风险工具 {name}",
                        )
                    )
                    session.commit()
                return json.dumps({"error": f"工具 {name} 为高风险操作，已创建审批单，等待人工审批"}, ensure_ascii=False), False
    fingerprint = hashlib.sha256(f"{name}:{tool_call.function.arguments}".encode()).hexdigest()
    with SessionLocal() as session:
        cached = session.execute(
            select(ToolCall).where(
                ToolCall.run_id == run_id,
                ToolCall.fingerprint == fingerprint,
                ToolCall.status == "ok",
            )
        ).scalar_one_or_none()
        if cached:
            logger.info("工具 %s 指纹重复，返回缓存结果", name)
            return cached.result, False
    start = time.perf_counter()
    try:
        data = tool.handler(**args)
        status = "ok"
    except Exception as e:
        data = {"error": str(e)}
        status = "error"
    duration_ms = int((time.perf_counter() - start) * 1000)
    result_json = json.dumps(data, ensure_ascii=False, default=str)
    with SessionLocal() as session:
        session.add(
            ToolCall(
                run_id=run_id,
                tool_name=name,
                args_json=tool_call.function.arguments,
                status=status,
                result=result_json,
                duration_ms=duration_ms,
                fingerprint=fingerprint,
            )
        )
        if status == "ok":
            session.add(Evidence(run_id=run_id, source=name, content=result_json))
        session.commit()
    logger.info("工具 %s 执行 %s，耗时 %dms", name, status, duration_ms)
    return result_json, True


def _parse_plan(text: str) -> list[str]:
    """解析 LLM 输出的计划 JSON，失败时返回单步兜底计划。"""
    try:
        plan = json.loads(text)
        if isinstance(plan, list) and plan and all(isinstance(s, str) for s in plan):
            return plan
    except json.JSONDecodeError:
        pass
    return ["调查任务相关系统信息并汇总"]

