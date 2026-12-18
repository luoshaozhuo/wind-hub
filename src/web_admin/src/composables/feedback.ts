import { ref } from 'vue'

const rank = { error: 3, warning: 2, info: 1, success: 0 }
type Level = keyof typeof rank
type Notice = { id: number; level: Level; text: string; scope: string; count: number; at: number }
export const notices = ref<Notice[]>([])
let serial = 0
function send(level: Level, text: string, scope = location.hash) {
  const now = Date.now()
  const current = notices.value.find(
    (item) => item.scope === scope && item.text === text && item.level === level,
  )
  if (current) {
    current.count++
    current.at = now
  } else notices.value.push({ id: ++serial, level, text, scope, count: 1, at: now })
  notices.value.sort((a, b) => rank[b.level] - rank[a.level] || a.id - b.id)
}
export const feedback = {
  success: (message: string) => send('success', message),
  error: (message: string) => send('error', message),
  warning: (message: string) => send('warning', message),
  info: (message: string) => send('info', message),
}
