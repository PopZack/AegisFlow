<script setup lang="ts">
// 应用外壳：左侧导航（工作台 / 审批中心 / 最近调查任务）+ 吸顶栏 + 路由视图；审批角标与任务数每 5 秒轮询
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { listApprovals, listTasks } from './api'
import type { TaskListItem } from './types'

const route = useRoute()
const router = useRouter()
const pending = ref(0)
const tasks = ref<TaskListItem[]>([])
let timer: number | undefined

const onTask = computed(() => route.path.startsWith('/tasks/'))
const title = computed(() => (route.path === '/approvals' ? '审批中心' : route.path === '/tasks' ? '最近调查任务' : onTask.value ? '任务详情' : '工作台'))

async function refreshSide() {
  try { pending.value = (await listApprovals('pending')).length } catch { pending.value = 0 }
  try { tasks.value = (await listTasks()).items } catch { /* 任务列表拉取失败时保留上次数据 */ }
}

onMounted(() => {
  refreshSide()
  timer = window.setInterval(refreshSide, 5000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <div class="app">
    <aside class="sidebar">
      <div class="brand"><div class="logo">A</div><div><strong>AegisFlow</strong><small>PERSONAL AI ADMIN</small></div></div>
      <nav class="nav">
        <div class="nav-label">WORKSPACE</div>
        <router-link to="/" class="nav-link" :class="{ active: route.path === '/' || onTask }"><span class="ico">▦</span>工作台</router-link>
        <router-link to="/approvals" class="nav-link" :class="{ active: route.path === '/approvals' }"><span class="ico">✓</span>审批中心<span v-if="pending" class="badge">{{ pending }}</span></router-link>
        <router-link to="/tasks" class="nav-link" :class="{ active: route.path === '/tasks' }"><span class="ico">☷</span>最近调查任务<span v-if="tasks.length" class="badge info">{{ tasks.length }}</span></router-link>
      </nav>
      <div class="side-bottom"><span class="online"></span>本机 Agent 在线<br><span style="padding-left:13px">Local Runtime · v0.1.0</span></div>
    </aside>
    <div class="main">
      <header class="topbar">
        <div class="crumb">Workspace / <b>{{ title }}</b></div>
        <div class="top-actions"><span class="hide-mobile">本机模式 · Windows</span><span>◉ 通知</span><div class="avatar">U</div></div>
      </header>
      <router-view />
    </div>
  </div>
</template>
