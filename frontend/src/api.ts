/** API 层：fetch 封装 + 类型化请求函数（对应后端 B1–B8）。 */

import type { Approval, MetricPoint, RunReport, SystemOverview, TaskListResponse, TaskResponse } from './types'

const BASE = '/api/v1'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`API ${res.status}: ${body}`)
  }
  return res.json() as Promise<T>
}

export function createTask(text: string): Promise<TaskResponse> {
  return request('/tasks', { method: 'POST', body: JSON.stringify({ request: text }) })
}

export function listTasks(status?: string, limit = 20, offset = 0): Promise<TaskListResponse> {
  const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (status) qs.set('status', status)
  return request(`/tasks?${qs}`)
}

export function getTask(taskId: string): Promise<TaskResponse> {
  return request(`/tasks/${taskId}`)
}

export function cancelTask(taskId: string): Promise<TaskResponse> {
  return request(`/tasks/${taskId}/cancel`, { method: 'POST' })
}

export function listApprovals(status?: string): Promise<Approval[]> {
  return request(`/approvals${status ? `?status=${status}` : ''}`)
}

export function decideApproval(id: number, action: 'approve' | 'reject'): Promise<Approval> {
  return request(`/approvals/${id}/decision`, { method: 'POST', body: JSON.stringify({ action }) })
}

export function getRunReport(runId: string): Promise<RunReport> {
  return request(`/runs/${runId}`)
}

export function getSystemOverview(): Promise<SystemOverview> {
  return request('/system/overview')
}

export function getMetricsHistory(minutes = 30): Promise<MetricPoint[]> {
  return request(`/system/metrics/history?minutes=${minutes}`)
}
