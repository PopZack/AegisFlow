"""Agent 包级常量：图与提示词版本戳，写入 agent_runs 供任务详情追溯（V9 7.13 第 2 步）。"""

from hashlib import sha1

from app.agent.prompts import PLAN_PROMPT, REPORT_PROMPT, SYSTEM_PROMPT

GRAPH_VERSION = "v9-2026-12"
PROMPT_VERSION = sha1((SYSTEM_PROMPT + PLAN_PROMPT + REPORT_PROMPT).encode("utf-8")).hexdigest()[:8]
