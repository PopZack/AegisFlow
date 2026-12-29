# AegisFlow — 个人电脑 AI 管家

本机只读调查 Agent：接收自然语言任务，规划调查步骤，调用只读工具采集系统证据，生成排查报告。默认安全（只读优先、白名单、高风险审批、Token 预算）。

## 架构

- **Agent**：LangGraph Plan-and-Execute（plan → execute×N → report），受限 ReAct 调工具
- **安全 Harness**：工具白名单注册、参数校验、高风险审批单、指纹去重、Token Budget、无进展熔断
- **MCP**：独立 stdio Server 暴露只读工具；Client 发现后按白名单注册（本地优先）
- **Skill**：关键词匹配场景技能，领域经验注入规划提示词
- **RAG**：docs/manual/*.md 分块 → 本地 sentence-transformers 向量化 → 余弦检索注入
- **Memory**：任务完成后 LLM 提取已确认经验（置信度 + TTL 30 天），相似任务召回注入
- **Trace**：LLM/工具分层轨迹落库，Run 成本报告 API（耗时/Token/失败点/成本）
- **Web**：FastAPI + SSE 实时事件流 + 前端工作台

## 快速开始

```bash
uv sync                          # 1. 安装依赖
cp .env.example .env             # 2. 配置（填入 LLM_API_KEY）
uv run uvicorn app.main:app --port 8000   # 3. 启动
# 打开 http://127.0.0.1:8000 工作台
```

Docker 方式：

```bash
docker compose up --build
```

## 数据库与升级

- 表结构由 Alembic 管理：基线 `migrations/versions/67e503b00602_baseline_v9.py`；`uv run alembic current` 查看版本，`uv run alembic upgrade head` 升级。
- 旧库升级：启动时自动幂等补列（`ensure_columns`）并建缺失表；启动前会在 `backup/` 生成 SQLite 快照（保留最近 7 份）。
- 手册索引为增量更新：仅内容哈希变化的手册会重新向量化；`GET /api/v1/system/healthz` 可查看索引条数与模型连通性。
- 接口认证：设置环境变量 `APP_TOKEN` 后，`/api/v1/tasks`、`/api/v1/approvals`、`/api/v1/runs` 需 `Authorization: Bearer <token>`，SSE 可用 `?token=`；不设置则关闭认证。

## 测试

```bash
uv run pytest tests/test_eval.py -v   # 场景回归（Mock Model，零 LLM 调用）
```

## API

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /api/v1/tasks | 提交调查任务 |
| GET | /api/v1/tasks/{id} | 查任务状态与报告 |
| GET | /api/v1/tasks/{id}/events | SSE 实时事件流 |
| GET | /api/v1/runs/{run_id} | Run 成本报告 |
| POST | /api/v1/approvals/{id}/approve | 审批高风险工具调用 |

## 项目结构

```
app/
  agent/    LangGraph 工作流（plan/execute/report 节点）
  api/      FastAPI 路由（tasks/approvals/runs）
  core/     配置/日志/事件总线/Trace
  db/       SQLAlchemy 模型（8 张表）与会话
  llm/      OpenAI 兼容 Provider（重试 + Trace）
  mcp/      MCP Client（发现/白名单/注册）
  mcp_server/  独立 MCP Server（stdio）
  memory/   经验提取与召回
  rag/      手册分块/向量化/检索
  skills/   场景技能匹配
  tools/    只读工具与注册中心
static/     前端工作台
tests/      评测场景与回归测试
docs/manual/  故障手册（RAG 素材）
```
