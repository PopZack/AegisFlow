<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { decideApproval, listApprovals } from '../api'
import type { Approval } from '../types'

const approvals = ref<Approval[]>([])
let timer: number | undefined

async function refresh() {
  approvals.value = await listApprovals('pending')
}

async function decide(id: number, action: 'approve' | 'reject') {
  await decideApproval(id, action)
  await refresh()
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 5000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <main class="approvals">
    <h1>审批中心</h1>
    <p v-if="approvals.length === 0">暂无待审批事项</p>
    <ul>
      <li v-for="a in approvals" :key="a.id" class="approval-card">
        <h2>{{ a.tool_name }}</h2>
        <p class="risk">风险：{{ a.risk === 'high' ? '高' : a.risk }}</p>
        <p class="args">{{ a.args_json }}</p>
        <p class="reason">{{ a.reason }}</p>
        <button @click="decide(a.id, 'approve')">批准</button>
        <button @click="decide(a.id, 'reject')">拒绝</button>
      </li>
    </ul>
  </main>
</template>
