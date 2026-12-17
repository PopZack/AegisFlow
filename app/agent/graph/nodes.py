import json
import logging
import time

from app.agent.graph.state import GraphState
from app.agent.prompts import PLAN_PROMPT, REPORT_PROMPT, SYSTEM_PROMPT
from app.db.database import SessionLocal
from app.db.models import Evidence, ToolCall
from app.llm.provider import chat
from app.tools.registry import registry

logger = logging.getLogger(__name__)

MAX_CALLS_PER_STEP = 3


def plan_node(state: GraphState) -> dict:
    """规划节点：LLM 根据任务生成调查计划。"""
    response = chat(
        [
            {"role": "system", "content": PLAN_PROMPT},
            {"role": "user", "content": state["request"]},
        ]
    )
    plan = _parse_plan(response.choices[0].message.content)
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
    tools = registry.list_openai_tools()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"执行调查步骤：{step}"},
    ]
    evidence = list(state["evidence"])
    total_tokens = state["total_tokens"]
    for _ in range(MAX_CALLS_PER_STEP):
        response = chat(messages, tools)
        total_tokens += response.usage.total_tokens
        message = response.choices[0].message
        if not message.tool_calls:
            break
        messages.append(message.model_dump())
        for tool_call in message.tool_calls:
            result = _execute_tool(state["run_id"], tool_call)
            evidence.append({"step": step, "tool": tool_call.function.name, "result": result})
            messages.append(
                {"role": "tool", "tool_call_id": tool_call.id, "content": result}
            )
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
        ]
    )
    return {
        "report": response.choices[0].message.content,
        "total_tokens": state["total_tokens"] + response.usage.total_tokens,
    }


def _execute_tool(run_id: str, tool_call) -> str:
    """执行工具并落库 ToolCall/Evidence（白名单/计时/异常保护）。"""
    name = tool_call.function.name
    args = json.loads(tool_call.function.arguments)
    tool = registry.get(name)
    if tool is None:
        return json.dumps({"error": f"未知工具: {name}"}, ensure_ascii=False)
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
            )
        )
        if status == "ok":
            session.add(Evidence(run_id=run_id, source=name, content=result_json))
        session.commit()
    logger.info("工具 %s 执行 %s，耗时 %dms", name, status, duration_ms)
    return result_json


def _parse_plan(text: str) -> list[str]:
    """解析 LLM 输出的计划 JSON，失败时返回单步兜底计划。"""
    try:
        plan = json.loads(text)
        if isinstance(plan, list) and plan and all(isinstance(s, str) for s in plan):
            return plan
    except json.JSONDecodeError:
        pass
    return ["调查任务相关系统信息并汇总"]

