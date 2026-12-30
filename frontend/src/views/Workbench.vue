<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createTask, getMetricsHistory, getSystemOverview, listTasks } from '../api'
import { pct } from '../ui'
import type { MetricPoint, SystemOverview, TaskListItem } from '../types'

const router = useRouter()
const text = ref('')
const overview = ref<SystemOverview | null>(null)
const history = ref<MetricPoint[]>([])
const tasks = ref<TaskListItem[]>([])
const submitting = ref(false)
const fetchedAt = ref<Date | null>(null)
const error = ref('')
let timer: number | undefined
const running = computed(() => tasks.value.filter(t => ['pending', 'running', 'awaiting_approval'].includes(t.status)).length)

const W = 600
const H = 160
function linePath(key: 'cpu' | 'mem'): string {
  const pts = history.value
  if (pts.length < 2) return ''
  const t0 = pts[0].ts
  const span = Math.max(1, pts[pts.length - 1].ts - t0)
  return pts.map((p, i) => `${i ? 'L' : 'M'}${(((p.ts - t0) / span) * W).toFixed(1)},${(H - (p[key] / 100) * H).toFixed(1)}`).join(' ')
}
const cpuPath = computed(() => linePath('cpu'))
const memPath = computed(() => linePath('mem'))
const cpuArea = computed(() => (cpuPath.value ? `${cpuPath.value} L${W},${H} L0,${H} Z` : ''))

async function refresh() {
  try {
    tasks.value = (await listTasks()).items
    overview.value = await getSystemOverview()
    history.value = await getMetricsHistory()
    fetchedAt.value = new Date()
    error.value = ''
  } catch (e) {
    error.value = `接口请求失败：${e}`
  }
}

async function submit() {
  if (!text.value.trim() || submitting.value) return
  submitting.value = true
  try {
    const task = await createTask(text.value.trim())
    text.value = ''
    router.push(`/tasks/${task.id}`)
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 5000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <main class="content workbench">
    <div class="page-head">
      <div><div class="eyebrow">PERSONAL COMPUTER INTELLIGENCE</div><h1>电脑运行总览</h1><div class="sub">你好，今天需要我帮你检查什么？这里是电脑当前状态和 Agent 工作情况。</div></div>
      <div class="actions"><button class="btn" @click="refresh">↻ 刷新状态</button></div>
    </div>
    <p v-if="error" class="error">{{ error }}</p>
    <div class="cards" v-if="overview">
          <div class="stat"><div class="stat-top"><span>CPU 使用率</span><span class="stat-icon">▥</span></div><strong>{{ overview.cpu_percent }}<small>%</small></strong><div class="bar"><i :style="{ width: pct(overview.cpu_percent) }"></i></div></div>
          <div class="stat"><div class="stat-top"><span>内存使用</span><span class="stat-icon">▤</span></div><strong>{{ overview.memory_percent }}<small>%</small></strong><div class="sub">{{ overview.memory_used_gb }} / {{ overview.memory_total_gb }} GB</div><div class="bar green"><i :style="{ width: pct(overview.memory_percent) }"></i></div></div>
          <div class="stat"><div class="stat-top"><span>系统盘 C:</span><span class="stat-icon">▱</span></div><strong>{{ overview.disk_percent }}<small>%</small></strong><div class="sub">剩余 {{ overview.disk_free_gb }} GB / 共 {{ overview.disk_total_gb }} GB</div><div class="bar amber"><i :style="{ width: pct(overview.disk_percent) }"></i></div></div>
          <div class="stat"><div class="stat-top"><span>进行中任务</span><span class="stat-icon">✧</span></div><strong>{{ running }}</strong><div class="sub">{{ running ? '● Agent 正在调查' : '● Agent 空闲' }}</div></div>
        </div>
        <p v-if="fetchedAt && !error" class="meta">系统指标采集于 {{ fetchedAt.toLocaleTimeString() }}</p>
        <section class="panel chart-panel">
          <div class="section-title"><h2>系统资源趋势</h2><span>最近 30 分钟 · {{ history.length }} 个采样点</span></div>
          <div class="chart">
            <svg v-if="cpuPath" viewBox="0 0 600 160" preserveAspectRatio="none">
              <defs><linearGradient id="cpuFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#4e86df" stop-opacity=".22"/><stop offset="1" stop-color="#4e86df" stop-opacity="0"/></linearGradient></defs>
              <path :d="cpuArea" fill="url(#cpuFill)" />
              <path :d="cpuPath" fill="none" stroke="#4e86df" stroke-width="2.5" vector-effect="non-scaling-stroke" />
              <path :d="memPath" fill="none" stroke="#27a889" stroke-width="2" vector-effect="non-scaling-stroke" />
            </svg>
            <p v-else class="empty">正在采样，几秒后即可看到趋势…</p>
            <div class="legend"><span><i class="dot" style="background:#4e86df"></i>CPU</span><span><i class="dot" style="background:#27a889"></i>内存</span></div>
          </div>
        </section>
        <section class="panel submit">
          <div class="section-title"><h2>新建调查任务</h2><span>Ctrl + Enter 快速提交</span></div>
          <textarea v-model="text" rows="3" placeholder="描述要调查的问题，例如：电脑最近很卡，帮我排查一下原因" @keydown.ctrl.enter="submit" @keydown.meta.enter="submit" />
          <div class="form-foot"><button class="btn primary" :disabled="submitting || !text.trim()" @click="submit">{{ submitting ? '提交中…' : '✧ 开始调查' }}</button></div>
        </section>
  </main>
</template>
