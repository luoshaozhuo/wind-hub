<script setup lang="ts">
import { computed, ref, nextTick, onUnmounted } from 'vue'

type Note = { page: string; target: string; area: string; text: string }
const key = 'windhub.review.v1'
const notes = ref<Note[]>([])
const warning = ref('')
try {
  const stored = JSON.parse(localStorage.getItem(key) || '[]')
  if (Array.isArray(stored)) notes.value = stored.filter((n) => n && typeof n.text === 'string')
} catch {
  warning.value = '无法读取本地清单，请及时复制。'
}
function persist() {
  try {
    localStorage.setItem(key, JSON.stringify(notes.value))
  } catch {
    warning.value = '无法保存到浏览器，离开前请复制。'
  }
}
const mode = ref<'idle' | 'pick' | 'edit' | 'list'>('idle')
const draft = ref<Note>()
const input = ref<HTMLTextAreaElement>()
const fallback = ref<HTMLTextAreaElement>()
const status = ref('')
let editing = -1
const start = ref<[number, number]>()
const box = ref({ left: 0, top: 0, width: 0, height: 0 })
function move(e: PointerEvent) {
  if (!start.value) return
  const [x, y] = start.value
  box.value = {
    left: Math.min(x, e.clientX),
    top: Math.min(y, e.clientY),
    width: Math.abs(x - e.clientX),
    height: Math.abs(y - e.clientY),
  }
}
function down(e: PointerEvent) {
  if (!e.isPrimary || e.button !== 0) return
  start.value = [e.clientX, e.clientY]
  move(e)
}
function edit(note: Note, index: number) {
  editing = index
  draft.value = { ...note }
  mode.value = 'edit'
  nextTick(() => input.value?.focus())
}
function pick(e: PointerEvent) {
  if (!start.value || !e.isPrimary) return
  move(e)
  start.value = undefined
  const { left, top, width, height } = box.value
  const hit = document
    .elementsFromPoint(left + width / 2, top + height / 2)
    .find((el) => !el.closest('.wh-review'))
  const target = hit?.closest('button,a,th,td,label,[role="tab"]') || hit
  const label =
    target?.getAttribute('aria-label') ||
    target?.textContent?.trim().replace(/\s+/g, ' ').slice(0, 48) ||
    target?.tagName ||
    '区域'
  const page = [
    location.hash || '/',
    document.querySelector('h1')?.textContent,
    document.querySelector('[role=tab][aria-selected=true]')?.textContent,
  ]
    .filter(Boolean)
    .join(' · ')
  const area = [
    innerWidth + '×' + innerHeight,
    '坐标 ' + left + ',' + top,
    width + height > 6 ? width + '×' + height : '',
  ]
    .filter(Boolean)
    .join(' / ')
  edit({ page, target: label, area, text: '' }, -1)
}
function close() {
  start.value = undefined
  mode.value = mode.value === 'edit' && editing >= 0 ? 'list' : 'idle'
  status.value = ''
}
function escape(e: KeyboardEvent) {
  if (e.key === 'Escape' && mode.value !== 'idle') {
    e.stopImmediatePropagation()
    close()
  }
}
window.addEventListener('keydown', escape, true)
onUnmounted(() => window.removeEventListener('keydown', escape, true))
function save() {
  if (!draft.value?.text.trim()) return
  notes.value[editing < 0 ? notes.value.length : editing] = {
    ...draft.value,
    text: draft.value.text.trim(),
  }
  persist()
  close()
}
function remove(i: number) {
  if (confirm('删除这条标注？')) {
    notes.value.splice(i, 1)
    status.value = ''
    persist()
  }
}
const batch = computed(
  () =>
    'Web Admin 修改清单\n' +
    notes.value
      .map((n, i) => i + 1 + '. ' + n.page + ' · ' + n.target + '（' + n.area + '）\n' + n.text)
      .join('\n\n'),
)
async function copy() {
  try {
    await navigator.clipboard.writeText(batch.value)
    status.value = '已复制，粘贴到会话即可'
  } catch {
    status.value = '请按 Ctrl+C 复制'
    await nextTick()
    fallback.value?.select()
  }
}
</script>

<template>
  <div class="wh-review">
    <div
      v-if="mode === 'pick'"
      class="veil"
      @pointerdown="down"
      @pointermove="move"
      @pointerup="pick"
      @pointercancel="start = undefined"
    >
      <div
        v-if="start"
        class="mark"
        :style="{
          left: box.left + 'px',
          top: box.top + 'px',
          width: box.width + 'px',
          height: box.height + 'px',
        }"
      />
    </div>
    <div v-if="mode === 'pick'" class="bar">
      点击元素或拖动框选 <button @click="close">取消</button>
    </div>
    <div v-else-if="mode === 'idle'" class="bar">
      <button class="primary" @click="mode = 'pick'">＋ 标注</button>
      <button @click="mode = 'list'">清单 {{ notes.length }}</button>
    </div>
    <section v-else>
      <header>
        <strong>{{ mode === 'edit' ? '修改要求' : '标注清单 · ' + notes.length }}</strong
        ><button @click="close">关闭</button>
      </header>
      <p v-if="warning">{{ warning }}</p>
      <template v-if="mode === 'edit' && draft">
        <p>{{ draft.page }} · {{ draft.target }}</p>
        <textarea
          ref="input"
          v-model="draft.text"
          placeholder="希望这里怎么改？"
          @keydown.ctrl.enter="save"
        />
        <button class="primary" :disabled="!draft.text.trim()" @click="save">保存标注</button>
      </template>
      <template v-else>
        <p v-if="!notes.length">点「＋ 标注」，再点击元素或框选页面区域。</p>
        <article v-for="(n, i) in notes" :key="i">
          <small>{{ i + 1 }} · {{ n.page }} · {{ n.target }}</small>
          <p>{{ n.text }}</p>
          <button @click="edit(n, i)">编辑</button><button @click="remove(i)">删除</button>
        </article>
        <footer v-if="notes.length">
          <textarea v-if="status.includes('Ctrl')" ref="fallback" readonly :value="batch" />
          <button class="primary" @click="copy">复制全部</button> {{ status }}
        </footer>
      </template>
    </section>
  </div>
</template>
<style scoped>
.wh-review {
  position: fixed;
  z-index: 2147483647;
  right: 16px;
  bottom: 16px;
  font: 14px/1.5 system-ui;
  color: #203350;
}
.bar,
section {
  background: white;
  border: 1px solid #cbd7e4;
  box-shadow: 0 4px 22px #13244333;
  border-radius: 12px;
  padding: 5px;
  position: relative;
}
.bar,
header {
  display: flex;
  gap: 4px;
  align-items: center;
  justify-content: space-between;
}
section {
  padding: 14px;
  width: min(350px, calc(100vw - 64px));
  max-height: 75vh;
  overflow: auto;
  overflow-wrap: anywhere;
}
button {
  cursor: pointer;
  border: 0;
  border-radius: 7px;
  background: #eff4fb;
  color: #254067;
  padding: 8px 12px;
  font: inherit;
}
button:hover {
  filter: brightness(0.94);
}
button:disabled {
  opacity: 0.5;
}
.primary {
  background: #1464ce;
  color: white;
}
article,
footer {
  border-top: 1px solid #dae3ef;
  padding: 10px 0;
}
footer,
header {
  background: white;
  position: sticky;
  bottom: 0;
}
header {
  top: 0;
  bottom: auto;
}
p {
  white-space: pre-wrap;
  margin: 8px 0;
}
textarea {
  box-sizing: border-box;
  display: block;
  width: 100%;
  height: 110px;
  border: 1px solid #90a4bc;
  border-radius: 6px;
  padding: 8px;
  margin: 10px 0;
  font: inherit;
  color: inherit;
  background: white;
}
.veil {
  position: fixed;
  inset: 0;
  cursor: crosshair;
  touch-action: none;
  background: #2075ff0a;
}
.mark {
  position: absolute;
  outline: 2px solid #167aff;
  background: #167aff24;
  pointer-events: none;
}
</style>
