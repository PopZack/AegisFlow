<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { cancelTask, getRunReport, getTask } from '../api'
import { subscribeTask } from '../sse'
import { renderMarkdown } from '../markdown'
import { briefArgs, duration, eventClass, eventText, fmtTime, statusClass, statusText, toolText } from '../ui'
import type { RunEvent, RunReport, TaskResponse } from '../types'

type ThinkItem = { kind: 'think'; text: string; live: boolean }
type ToolItem = { kind: 'tool'; tool: string; args: string; result?: string }
type StepItem = ThinkItem | ToolItem
interface Step { index: number; title: string; status: 'running' | 'done'; items: StepItem[] }

const route = useRoute()
const taskId = String(route.params.id)
const task = ref<TaskResponse | null>(null)
const report = ref<RunReport | null>(null)
const plan = ref<string[]>([])
const steps = ref<Step[]>([])
const system = ref<RunEvent[]>([])
const reportLive = ref('')
let curStep: Step | null = null
let curThink: ThinkItem | null = null
let unsubscribe: (() => void) | undefined

const ACTIVE = ['pending', 'running', 'awaiting_approval']
const reportHtml = computed(() => (task.value?.result ? renderMarkdown(task.value.result) : ''))
const liveHtml = computed(() => (task.value?.result ? '' : renderMarkdown(reportLive.value)))
const doneCount = computed(() => steps.value.filter(s => s.status === 'done').length)
const isRunning = computed(() => !!task.value && ACTIVE.includes(task.value.status))
const progressPct = computed(() => `${plan.value.length ? Math.round((doneCount.value / plan.value.length) * 100) : 0}%`)
const needApproval = computed(() => system.value.some(e => e.type === 'approval_required'))
const ragSources = computed(() => {
  const by = report.value?.by_rag?.by_source
  return by ? Object.entries(by).map(([s, n]) => `${s}×${n}`).join('、') || '无' : ''
})
const reportHint = computed(() => (task.value?.status === 'failed' ? '任务失败，未生成报告' : 'Agent 正在调查，报告完成后在此显示…'))

function manualRefs(e: RunEvent): string {
  const refs = e.refs as { source: string; chunk_index: number }[] | undefined
  return refs ? refs.map(r => `${r.source}#${r.chunk_index}`).join('、') : ''
}

async function loadTask() {
  task.value = await getTask(taskId)
  if (task.value.run_id && !report.value) {
    report.value = await getRunReport(task.value.run_id)
  }
  if (curStep && !isRunning.value) curStep.status = 'done'
}

function onEvent(event: RunEvent) {
  if (event.type === 'llm_delta') {
    if (event.node === 'report') reportLive.value += String(event.text ?? '')
    else if (curStep) {
      if (!curThink || !curThink.live) {
        curThink = reactive<ThinkItem>({ kind: 'think', text: '', live: true })
        curStep.items.push(curThink)
      }
      curThink.text += String(event.text ?? '')
    }
    return
  }
  if (event.type === 'assistant_message') {
    if (curStep) {
      if (!curThink) {
        curThink = reactive<ThinkItem>({ kind: 'think', text: '', live: false })
        curStep.items.push(curThink)
      }
      curThink.text = String(event.text ?? '')
      curThink.live = false
      curThink = null
    }
    return
  }
  if (event.type === 'plan_created') {
    plan.value = (event.plan as string[]) ?? []
    return
  }
  if (event.type === 'step_started') {
    if (curStep) curStep.status = 'done'
    curThink = null
    curStep = reactive<Step>({ index: Number(event.step_index ?? steps.value.length), title: String(event.step ?? ''), status: 'running', items: [] })
    steps.value.push(curStep)
    return
  }
  if (event.type === 'tool_called') {
    curThink = null
    curStep?.items.push(reactive<ToolItem>({ kind: 'tool', tool: String(event.tool ?? ''), args: String(event.args ?? ''), result: event.result ? String(event.result) : undefined }))
    return
  }
  system.value.push(event)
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
        <button v-if="isRunning" class="btn warn" @click="cancel">■ 停止任务</button>
        <router-link class="btn" to="/tasks">← 返回任务列表</router-link>
      </div>
    </div>
    <div class="grid-detail">
      <section class="panel timeline">
        <div class="section-title"><h2>调查过程</h2><span>步骤 {{ doneCount }}/{{ plan.length || steps.length || '–' }} · 实时推送</span></div>
        <div class="progress" v-if="plan.length"><i :style="{ width: progressPct }"></i></div>
        <ol class="plan" v-if="plan.length">
          <li v-for="(s, i) in plan" :key="i" :class="{ done: i < doneCount, current: isRunning && i === doneCount }">{{ i < doneCount ? '✓' : i === doneCount && isRunning ? '▶' : '○' }} {{ s }}</li>
        </ol>
        <div v-if="needApproval" class="notice warn">⚠ 有工具调用正在等待你的审批。<router-link to="/approvals">前往审批中心 →</router-link></div>
        <p v-if="steps.length === 0 && system.length === 0" class="empty">等待事件…</p>
        <div v-for="st in steps" :key="st.index" class="step" :class="st.status">
          <div class="step-head">
            <span class="tl-dot"></span>
            <b>步骤 {{ st.index + 1 }} · {{ st.title }}</b>
            <span class="status" :class="st.status === 'done' ? 'ok' : 'run'">{{ st.status === 'done' ? '已完成' : '进行中' }}</span>
          </div>
          <div class="step-body">
            <template v-for="(it, j) in st.items" :key="j">
              <details v-if="it.kind === 'think'" class="think" :class="{ live: it.live }" :open="it.live">
                <summary>💭 思考{{ it.live ? '中…' : ` · ${it.text.length} 字` }}</summary>
                <p>{{ it.text }}<span v-if="it.live" class="cursor">▍</span></p>
              </details>
              <div v-else class="tool-card">
                <div class="tool-head">🔧 {{ toolText(it.tool) }}<code>{{ briefArgs(it.args) }}</code><span class="status ok">完成</span></div>
                <details v-if="it.result"><summary>查看结果</summary><pre>{{ it.result }}</pre></details>
              </div>
            </template>
          </div>
        </div>
        <details class="system" v-if="system.length">
          <summary>系统事件（{{ system.length }}）</summary>
          <ul class="tl">
            <li v-for="(e, i) in system" :key="i" class="tl-item" :class="eventClass(e.type)">
              <span class="tl-dot"></span>
              <div class="tl-body">
                <div class="tl-head"><b>{{ eventText(e.type) }}</b><span v-if="e.tool" class="tl-tool">{{ toolText(String(e.tool)) }}</span><time>#{{ i + 1 }}</time></div>
                <div v-if="e.refs" class="tl-refs">手册 {{ manualRefs(e) }}</div>
                <details v-if="e.result"><summary>查看结果</summary><pre>{{ e.result }}</pre></details>
              </div>
            </li>
          </ul>
        </details>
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
    <section class="panel report" v-if="reportHtml || liveHtml">
      <div class="section-title"><h2>调查报告</h2><span>{{ reportHtml ? '结论可追溯至证据 [E#] 与手册来源' : '正在生成…' }}</span></div>
      <div class="markdown" v-html="reportHtml || liveHtml"></div>
    </section>
    <section class="panel report" v-else-if="task">
      <div class="section-title"><h2>调查报告</h2></div>
      <p class="empty">{{ reportHint }}</p>
    </section>
  </main>
</template>
