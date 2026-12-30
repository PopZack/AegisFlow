<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { decideApproval, listApprovals } from '../api'
import { fmtTime } from '../ui'
import type { Approval } from '../types'

const approvals = ref<Approval[]>([])
let timer: number | undefined
const RISK: Record<string, string> = { high: '高风险', medium: '中风险', low: '低风险' }

async function refresh() {
  approvals.value = await listApprovals('pending')
}

async function decide(id: number, action: 'approve' | 'reject') {
  await decideApproval(id, action)
  await refresh()
}

function riskText(r: string): string { return RISK[r] ?? r }
function prettyArgs(s: string): string {
  try { return JSON.stringify(JSON.parse(s), null, 2) } catch { return s }
}

onMounted(() => {
  refresh()
  timer = window.setInterval(refresh, 5000)
})
onUnmounted(() => window.clearInterval(timer))
</script>

<template>
  <main class="content approvals">
    <div class="page-head">
      <div><div class="eyebrow">HUMAN IN THE LOOP</div><h1>审批中心</h1><div class="sub">所有可能改变电脑状态的操作，都需要你明确批准后才会执行。</div></div>
      <div class="actions"><button class="btn" @click="refresh">↻ 刷新</button></div>
    </div>
    <section v-if="approvals.length === 0" class="panel empty">暂无待审批事项</section>
    <div v-else class="approval-list">
      <section v-for="a in approvals" :key="a.id" class="panel approval-card">
        <div class="event">
          <div class="event-icon" :class="{ danger: a.risk === 'high' }">!</div>
          <div><h2>{{ a.tool_name }}</h2><p class="sub">{{ a.reason }}</p><time>Run {{ a.run_id }} · {{ fmtTime(a.created_at) }}</time></div>
        </div>
        <dl class="kv">
          <dt>风险等级</dt><dd><span class="status" :class="a.risk === 'high' ? 'fail' : 'warn'">{{ riskText(a.risk) }}</span></dd>
          <dt>执行参数</dt><dd><pre class="args">{{ prettyArgs(a.args_json) }}</pre></dd>
        </dl>
        <div class="actions">
          <button class="btn primary" @click="decide(a.id, 'approve')">✓ 批准执行</button>
          <button class="btn danger" @click="decide(a.id, 'reject')">✕ 拒绝</button>
        </div>
      </section>
    </div>
  </main>
</template>
