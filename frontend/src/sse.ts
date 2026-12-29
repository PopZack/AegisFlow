/** SSE 层：事件流订阅，Last-Event-ID 断线续传由浏览器原生处理。 */

import type { RunEvent } from './types'

const TERMINAL = new Set(['task_completed', 'task_failed', 'task_cancelled'])

export function subscribeTask(
  taskId: string,
  onEvent: (event: RunEvent) => void,
  after = 0,
): () => void {
  const source = new EventSource(`/api/v1/tasks/${taskId}/events?after=${after}`)
  source.onmessage = (e) => {
    const event = JSON.parse(e.data) as RunEvent
    onEvent(event)
    if (TERMINAL.has(event.type)) {
      source.close()
    }
  }
  source.onerror = () => {
    // 浏览器自动重连并携带 Last-Event-ID；持续失败由调用方超时兜底
  }
  return () => source.close()
}
