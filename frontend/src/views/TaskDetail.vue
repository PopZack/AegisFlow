<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { cancelTask, getRunReport, getTask } from '../api'
import { subscribeTask } from '../sse'
import { renderMarkdown } from '../markdown'
import { duration, eventClass, eventText, fmtTime, statusClass, statusText } from '../ui'
import type { RunEvent, RunReport, TaskResponse } from '../types'

const route = useRoute()
const taskId = String(route.params.id)
const task = ref<TaskResponse | null>(null)
const report = ref<RunReport | null>(null)
const events = ref<RunEvent[]>([])

const reportHtml = computed(() => (task.value?.result ? renderMarkdown(task.value.result) : ''))
const ragSources = computed(() => {
  const by = report.value?.by_rag?.by_source
  return by ? Object.entries(by).map(([s, n]) => `${s}×${n}`).join('、') || '无' : ''
})
const reportHint = computed(() => (task.value?.status === 'failed' ? '任务失败，未生成报告' : 'Agent 正在调查，报告完成后在此显示…'))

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
  <main class="content task-detail">
    <div class="page-head">
      <div><div class="eyebrow">INVESTIGATION</div><h1>任务详情</h1><div class="sub">{{ task?.request ?? '加载中…' }}</div></div>
      <div class="actions">
        <span v-if="task" class="status" :class="statusClass(task.status)">{{ statusText(task.status) }}</span>
        <button v-if="task && (task.status === 'running' || task.status === 'awaiting_approval')" class="btn warn" @click="cancel">■ 停止任务</button>
        <router-link class="btn" to="/tasks">← 返回任务列表</router-link>
      </div>
    </div>
    <div class="grid-detail">
      <section class="panel timeline">
        <div class="section-title"><h2>执行时间线</h2><span>{{ events.length }} 个事件 · 实时推送</span></div>
        <p v-if="events.length === 0" class="empty">等待事件…</p>
        <ul v-else class="tl">
          <li v-for="(e, i) in events" :key="i" class="tl-item" :class="eventClass(e.type)">
            <span class="tl-dot"></span>
            <div>
              <div class="tl-head"><b>{{ eventText(e.type) }}</b><span v-if="e.tool" class="tl-tool">{{ e.tool }}</span><time>#{{ i + 1 }}</time></div>
              <div v-if="e.refs" class="tl-refs">手册 {{ manualRefs(e) }}</div>
              <details v-if="e.result"><summary>查看结果</summary><pre>{{ e.result }}</pre></details>
            </div>
          </li>
        </ul>
      </section>
      <aside>
        <section class="panel" v-if="task">
          <div class="section-title"><h2>任务信息</h2></div>
          <dl class="kv">
            <dt>创建时间</dt><dd>{{ fmtTime(task.created_at) }}</dd>
            <dt>执行耗时</dt><dd>{{ duration(task.created_at, task.finished_at) }}</dd>
            <dt>Run ID</dt><dd class="mono">{{ task.run_id ?? '—' }}</dd>
          </dl>
        </section>
        <section class="panel" v-if="report">
          <div class="section-title"><h2>运行成本</h2><span>{{ report.model }}</span></div>
          <dl class="kv">
            <dt>LLM 调用</dt><dd>{{ report.llm.calls }} 次</dd>
            <dt>Token</dt><dd>{{ report.llm.tokens }}</dd>
            <dt>费用</dt><dd>¥{{ report.cost_yuan }} <span class="muted">全主模型 ¥{{ report.estimated_cost_if_full }}</span></dd>
            <dt>工具调用</dt><dd>{{ report.tools.calls }} 次</dd>
            <template v-if="report.by_rag"><dt>手册检索</dt><dd>{{ report.by_rag.retrievals }} 条 · {{ ragSources }}</dd></template>
            <template v-if="report.versions"><dt>版本</dt><dd class="mono">图 {{ report.versions.graph }} / 提示词 {{ report.versions.prompt }}</dd></template>
          </dl>
        </section>
      </aside>
    </div>
    <section class="panel report" v-if="reportHtml">
      <div class="section-title"><h2>调查报告</h2><span>结论可追溯至证据 [E#] 与手册来源</span></div>
      <div class="markdown" v-html="reportHtml"></div>
    </section>
    <section class="panel report" v-else-if="task">
      <div class="section-title"><h2>调查报告</h2></div>
      <p class="empty">{{ reportHint }}</p>
    </section>
  </main>
</template>
