<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createTask, getSystemOverview, listTasks } from '../api'
import type { SystemOverview, TaskListItem } from '../types'

const router = useRouter()
const text = ref('')
const overview = ref<SystemOverview | null>(null)
const tasks = ref<TaskListItem[]>([])
const submitting = ref(false)
const fetchedAt = ref<Date | null>(null)
const error = ref('')
let timer: number | undefined

async function refresh() {
  try {
    tasks.value = (await listTasks()).items
    overview.value = await getSystemOverview()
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
  <main class="workbench">
    <h1>AegisFlow 工作台</h1>
    <section class="overview" v-if="overview">
      <h2>系统概览</h2>
      <p class="meta">采集时间 {{ fetchedAt?.toLocaleTimeString() }}<span v-if="error" class="stale">数据较旧</span></p>
      <p>CPU {{ overview.cpu_percent }}% ｜ 内存 {{ overview.memory_percent }}%（{{ overview.memory_used_gb }}/{{ overview.memory_total_gb }} GB）</p>
      <p>C 盘 {{ overview.disk_used_gb }}/{{ overview.disk_total_gb }} GB（{{ overview.disk_percent }}%）</p>
    </section>
    <p v-if="error" class="error">{{ error }}</p>
    <section class="submit">
      <textarea v-model="text" rows="3" placeholder="描述要调查的问题…" />
      <button :disabled="submitting" @click="submit">提交调查</button>
    </section>
    <section class="tasks">
      <h2>最近任务</h2>
      <p v-if="tasks.length === 0 && !error">暂无任务</p>
      <ul>
        <li v-for="t in tasks" :key="t.id" @click="router.push(`/tasks/${t.id}`)">
          <span class="status">{{ t.status }}</span> {{ t.request }}
        </li>
      </ul>
    </section>
  </main>
</template>
