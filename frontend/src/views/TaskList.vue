<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listTasks } from '../api'
import { duration, fmtTime, statusClass, statusText } from '../ui'
import type { TaskListItem } from '../types'

const router = useRouter()
const tasks = ref<TaskListItem[]>([])
const error = ref('')
let timer: number | undefined

async function refresh() {
  try {
    tasks.value = (await listTasks()).items
    error.value = ''
  } catch (e) {
    error.value = `接口请求失败：${e}`
  }
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 5000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <main class="content task-list-page">
    <div class="page-head">
      <div><div class="eyebrow">INVESTIGATIONS</div><h1>最近调查任务</h1><div class="sub">共 {{ tasks.length }} 条，每 5 秒自动刷新；点击任意任务查看执行时间线与报告。</div></div>
      <div class="actions"><router-link class="btn primary" to="/">✧ 新建调查任务</router-link></div>
    </div>
    <p v-if="error" class="error">{{ error }}</p>
    <section class="panel">
      <p v-if="tasks.length === 0 && !error" class="empty">暂无任务，回到工作台输入问题开始第一次调查</p>
      <table v-else class="table">
        <thead><tr><th>任务</th><th>状态</th><th>创建时间</th><th>执行耗时</th></tr></thead>
        <tbody>
          <tr v-for="t in tasks" :key="t.id" @click="router.push(`/tasks/${t.id}`)">
            <td class="req">{{ t.request }}</td>
            <td><span class="status" :class="statusClass(t.status)">{{ statusText(t.status) }}</span></td>
            <td class="muted">{{ fmtTime(t.created_at) }}</td>
            <td class="muted">{{ duration(t.created_at, t.finished_at) }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>
