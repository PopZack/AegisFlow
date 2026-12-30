/** 简易 Markdown 渲染：标题 / 有序无序列表 / 围栏代码块 / 加粗 / 行内代码 / 分隔线；先转义 HTML 再逐行组装，不引第三方库。 */
const ESC: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }

function esc(s: string): string { return s.replace(/[&<>"]/g, c => ESC[c] ?? c) }

/** 行内语法：先转义，再识别 `code` 与 **加粗**。 */
function inline(s: string): string {
  return esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
}

export function renderMarkdown(src: string): string {
  const out: string[] = []
  let list: 'ul' | 'ol' | null = null
  let code = false
  const closeList = () => { if (list) { out.push(`</${list}>`); list = null } }
  for (const raw of src.split('\n')) {
    const line = raw.replace(/\s+$/, '')
    if (line.startsWith('```')) { out.push(code ? '</code></pre>' : '<pre><code>'); code = !code; continue }
    if (code) { out.push(esc(line)); continue }
    const h = /^(#{1,6})\s+(.*)$/.exec(line)
    if (h) { closeList(); out.push(`<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`); continue }
    if (/^\s*[-*]\s+/.test(line)) {
      if (list !== 'ul') { closeList(); out.push('<ul>'); list = 'ul' }
      out.push(`<li>${inline(line.replace(/^\s*[-*]\s+/, ''))}</li>`); continue
    }
    if (/^\s*\d+[.)]\s+/.test(line)) {
      if (list !== 'ol') { closeList(); out.push('<ol>'); list = 'ol' }
      out.push(`<li>${inline(line.replace(/^\s*\d+[.)]\s+/, ''))}</li>`); continue
    }
    if (/^\s*(---+|\*\*\*+)\s*$/.test(line)) { closeList(); out.push('<hr>'); continue }
    if (!line.trim()) { closeList(); continue }
    closeList(); out.push(`<p>${inline(line)}</p>`)
  }
  if (code) out.push('</code></pre>')
  closeList()
  return out.join('\n')
}
