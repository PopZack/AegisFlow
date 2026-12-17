import json
import logging
import time
import uuid

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.state import AgentState
from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import AgentRun, Evidence, Task, ToolCall, utc_now
from app.llm.provider import chat
from app.tools.registry import registry

logger = logging.getLogger(__name__)


def run_agent(task_id: str, request: str) -> str:
    run_id = str(uuid.uuid4())
    state = AgentState(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": request},
        ]
    )
    tools = registry.list_openai_tools()
    with SessionLocal() as session:
        session.add(AgentRun(id=run_id, task_id=task_id, model=settings.llm_model))
        session.commit()
        while state.step < settings.agent_max_steps:
            state.step += 1
            response = chat(state.messages, tools)
            state.total_tokens += response.usage.total_tokens
            message = response.choices[0].message
            if message.tool_calls:
                state.messages.append(message.model_dump())
                for tool_call in message.tool_calls:
                    result = _execute_tool(session, run_id, tool_call)
                    state.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": result,
                        }
                    )
            else:
                report = message.content
                _finish(session, task_id, run_id, state, report)
                return report
        report = "调查步数达到上限，未能完成任务。"
        _finish(session, task_id, run_id, state, report)
        return report


def _execute_tool(session, run_id: str, tool_call) -> str:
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


def _finish(session, task_id: str, run_id: str, state: AgentState, report: str) -> None:
    run = session.get(AgentRun, run_id)
    run.status = "completed"
    run.token_usage = state.total_tokens
    task = session.get(Task, task_id)
    task.status = "completed"
    task.result = report
    task.finished_at = utc_now()
    session.commit()
