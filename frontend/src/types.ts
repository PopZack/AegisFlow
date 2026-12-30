/** 契约类型：与后端第 08 章 B1–B8 字段一一对应。 */

export type TaskStatus = 'pending' | 'running' | 'awaiting_approval' | 'completed' | 'failed' | 'cancelled'

export interface TaskResponse {
  id: string
  request: string
  status: TaskStatus
  result: string | null
  run_id: string | null
  created_at: string
  finished_at: string | null
}

export interface TaskListItem {
  id: string
  request: string
  status: TaskStatus
  run_id: string | null
  created_at: string
  finished_at: string | null
}

export interface TaskListResponse {
  items: TaskListItem[]
  total: number
}

export interface Approval {
  id: number
  run_id: string
  tool_name: string
  args_json: string
  reason: string
  risk: string
  status: 'pending' | 'approved' | 'rejected' | 'expired'
  decided_at: string | null
  created_at: string
}

export interface RunReport {
  run_id: string
  task_id: string
  model: string
  status: string
  llm: { calls: number; duration_ms: number; tokens: number; by_node: Record<string, { calls: number; duration_ms: number; tokens: number }> }
  tools: { calls: number; duration_ms: number }
  failures: { layer: string; node: string; error: string }[]
  cost_yuan: number
  estimated_cost_if_full: number
  by_rag?: { retrievals: number; by_source: Record<string, number>; top: { source: string; chunk_index: number; score: number }[] }
  versions?: { graph: string; prompt: string }
}

export interface SystemOverview {
  cpu_percent: number
  memory_percent: number
  memory_used_gb: number
  memory_total_gb: number
  os: string
  disk_total_gb: number
  disk_used_gb: number
  disk_free_gb: number
  disk_percent: number
}

export interface MetricPoint {
  ts: number
  cpu: number
  mem: number
}

export type EventType =
  | 'task_started' | 'task_completed' | 'task_failed' | 'task_cancelled'
  | 'skill_loaded' | 'knowledge_loaded' | 'plan_created' | 'step_started'
  | 'tool_called' | 'approval_required' | 'state_changed'
  | 'budget_exhausted' | 'cancel_requested' | 'manual_missed'
  | 'llm_delta' | 'assistant_message'

export interface RunEvent {
  type: EventType
  [key: string]: unknown
}
