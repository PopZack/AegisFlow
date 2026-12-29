<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { cancelTask, getRunReport, getTask } from '../api'
import { subscribeTask } from '../sse'
import type { RunEvent, RunReport, TaskResponse } from '../types'

const route = useRoute()
const taskId = String(route.params.id)
const task = ref<TaskResponse | null>(null)
const report = ref<RunReport | null>(null)
const events = ref<RunEvent[]>([])

function manualRefs(e: RunEvent): string {
  const refs = e.refs as { source: string; chunk_index: number }[] | undefined
  return refs ? refs.map(r => `${r.source}#${r.chunk_index}`).join('、') : ''
}
let unsubscribe: (() => void) | undefined

async function loadTask() {
  task.value = await getTask(taskId)
  if (task.value.run_id && !report.value) {
    report.value = await getRunReport(task.value.run_id)
  }
}

function onEvent(event: RunEvent) {
  events.value.push(event)
  if (['task_completed', 'task_failed', 'task_cancelled', 'state_changed'].includes(event.type)) {
    loadTask()
  }
}

onMounted(() => {
  loadTask()
  unsubscribe = subscribeTask(taskId, onEvent)
})
onUnmounted(() => unsubscribe?.())

async function cancel() {
  await cancelTask(taskId)
  loadTask()
}
</script>

<template>
  <main class="task-detail">
    <h1>任务详情</h1>
    <p v-if="task">
      状态：{{ task.status }}
      <button v-if="task.status === 'running' || task.status === 'awaiting_approval'" @click="cancel">取消任务</button>
    </p>
    <section class="timeline">
      <h2>执行时间线</h2>
      <ul>
        <li v-for="(e, i) in events" :key="i">
          {{ e.type }}<span v-if="e.tool"> — {{ e.tool }}</span>
          <span v-if="e.refs"> — 手册 {{ manualRefs(e) }}</span>
          <details v-if="e.result"><summary>查看结果</summary><pre>{{ e.result }}</pre></details>
        </li>
      </ul>
    </section>
    <section class="report" v-if="task?.result">
      <h2>报告</h2>
      <pre>{{ task.result }}</pre>
    </section>
    <section class="cost" v-if="report">
      <h2>成本</h2>
      <p>LLM {{ report.llm.calls }} 次 ｜ Token {{ report.llm.tokens }} ｜ ¥{{ report.cost_yuan }}（全主模型 ¥{{ report.estimated_cost_if_full }}）</p>
      <p v-if="report.by_rag">检索 {{ report.by_rag.retrievals }} 条 ｜ 命中 {{ Object.entries(report.by_rag.by_source).map(([s, n]) => `${s}×${n}`).join('、') || '无' }}</p>
      <p v-if="report.versions">版本 图 {{ report.versions.graph }} ｜ 提示词 {{ report.versions.prompt }}</p>
    </section>
  </main>
</template>
