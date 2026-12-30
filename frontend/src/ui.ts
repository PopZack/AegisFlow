/** 界面辅助：状态/事件中文文案、时间线样式类、时间与耗时格式化（工作台与任务详情共用）。 */
import type { EventType, TaskStatus } from './types'

const STATUS: Record<TaskStatus, [string, string]> = {
  pending: ['排队中', 'idle'], running: ['调查中', 'run'], awaiting_approval: ['待审批', 'warn'],
  completed: ['已完成', 'ok'], failed: ['失败', 'fail'], cancelled: ['已取消', 'idle'],
}
export function statusText(s: TaskStatus): string { return STATUS[s][0] }
export function statusClass(s: TaskStatus): string { return STATUS[s][1] }

const EVENT: Record<EventType, string> = {
  task_started: '任务开始', task_completed: '任务完成', task_failed: '任务失败', task_cancelled: '任务取消',
  skill_loaded: '加载场景技能', knowledge_loaded: '检索手册', plan_created: '生成调查计划', step_started: '开始执行步骤',
  tool_called: '调用工具', approval_required: '等待人工审批', state_changed: '状态变更', budget_exhausted: 'Token 预算耗尽',
  cancel_requested: '请求取消', manual_missed: '手册未命中',
}
export function eventText(t: EventType): string { return EVENT[t] ?? t }
export function eventClass(t: EventType): string {
  if (t === 'task_completed') return 'ok'
  if (t === 'task_failed' || t === 'budget_exhausted') return 'fail'
  if (t === 'approval_required') return 'warn'
  if (['task_started', 'plan_created', 'step_started', 'tool_called', 'skill_loaded', 'knowledge_loaded'].includes(t)) return 'run'
  return 'idle'
}

export function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return isNaN(d.getTime()) ? iso : d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

/** 两个时间点之间的耗时，格式 mm:ss；缺任一端或无法解析时显示「—」。 */
export function duration(startIso: string | null | undefined, endIso: string | null | undefined): string {
  const a = startIso ? new Date(startIso).getTime() : NaN
  const b = endIso ? new Date(endIso).getTime() : NaN
  if (isNaN(a) || isNaN(b)) return '—'
  const s = Math.max(0, Math.round((b - a) / 1000))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

export function pct(v: number): string { return `${Math.min(100, Math.max(0, v))}%` }
