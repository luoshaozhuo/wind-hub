<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ChatDotRound } from '@element-plus/icons-vue'

defineProps<{ mobile: boolean }>()

const open = ref(false)
const trigger = ref<HTMLElement>()
function closeOutside(event: PointerEvent) {
  if (!open.value) return
  const path = event.composedPath()
  if (trigger.value && path.includes(trigger.value)) return
  if (path.some((node) => node instanceof Element && node.classList.contains('assistant-drawer')))
    return
  open.value = false
}
onMounted(() => document.addEventListener('pointerdown', closeOutside, true))
onUnmounted(() => document.removeEventListener('pointerdown', closeOutside, true))
const draft = ref('')
const turns = ref<{ id: number; question: string; reply: string }[]>([])
const thread = ref<HTMLElement>()
const prompts = [
  {
    question: '哪里能看设备状态？',
    reply: '通过顶部「设备监控」进入设备测点页面，选择设备即可查看最新值、质量和源时间。',
  },
  {
    question: '哪里能看系统诊断？',
    reply: '在「Admin → 系统诊断」可查看主机探测、端口探测、协议测试和运行日志入口。',
  },
]
let counter = 0

async function scrollToLatest() {
  await nextTick()
  if (thread.value) thread.value.scrollTop = thread.value.scrollHeight
}

function submit(value = draft.value) {
  const question = value.trim()
  if (!question) return
  const reply =
    prompts.find((item) => item.question === question)?.reply ??
    '这条消息仅留在当前预览里。AI 模型还未接入，暂时不能回答自由提问。'
  turns.value = [...turns.value.slice(-39), { id: ++counter, question, reply }]
  draft.value = ''
  void scrollToLatest()
}
</script>

<template>
  <span ref="trigger">
    <el-button
      :icon="ChatDotRound"
      aria-label="AI助理"
      :circle="mobile"
      :aria-expanded="open"
      aria-haspopup="dialog"
      size="small"
      @click="open = !open"
      ><span v-if="!mobile">AI助理</span></el-button
    >
  </span>
  <el-drawer
    v-model="open"
    title="AI助理"
    direction="rtl"
    :size="mobile ? '100%' : 'min(26rem, 56vw)'"
    :modal="mobile"
    :modal-penetrable="!mobile"
    :trap-focus="mobile"
    :lock-scroll="mobile"
    :close-on-click-modal="mobile"
    append-to-body
    class="assistant-drawer"
    @opened="scrollToLatest"
  >
    <div class="assistant-panel">
      <el-alert
        title="会话预览 · 未连接 AI 模型"
        type="info"
        description="消息只留在当前标签页，不读取现场数据，也不会下发操作。"
        :closable="false"
        show-icon
      />
      <div ref="thread" class="assistant-thread" role="log" aria-label="AI助理会话" tabindex="0">
        <p v-if="!turns.length" class="app-body">可以先试试这两个示例问题。</p>
        <div v-if="!turns.length" class="assistant-prompts">
          <el-button
            v-for="item in prompts"
            :key="item.question"
            size="small"
            @click="submit(item.question)"
          >
            {{ item.question }}
          </el-button>
        </div>
        <div v-for="turn in turns" :key="turn.id" class="assistant-turn">
          <p class="assistant-message assistant-message-user">
            <strong>你</strong><br />{{ turn.question }}
          </p>
          <p class="assistant-message"><strong>预览回复</strong><br />{{ turn.reply }}</p>
        </div>
      </div>
      <form class="assistant-composer" @submit.prevent="submit()">
        <el-input
          v-model="draft"
          type="textarea"
          :rows="2"
          maxlength="500"
          aria-label="输入消息"
          placeholder="输入消息"
        />
        <el-button native-type="submit" type="primary" :disabled="!draft.trim()">发送</el-button>
      </form>
    </div>
  </el-drawer>
</template>

<style scoped>
.assistant-panel {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  height: 100%;
  gap: var(--app-space-3);
}
.assistant-thread {
  overflow: auto;
  min-height: 0;
}
.assistant-turn,
.assistant-composer {
  display: grid;
  gap: var(--app-space-2);
}
.assistant-composer .el-button {
  justify-self: end;
}
.assistant-prompts {
  display: flex;
  gap: var(--app-space-2);
  flex-wrap: wrap;
}
.assistant-prompts .el-button + .el-button {
  margin-left: 0;
}
.assistant-message {
  margin: 0 0 var(--app-space-2);
  padding: var(--app-space-2) var(--app-space-3);
  border-radius: var(--app-card-radius);
  background: var(--app-bg-subtle);
  justify-self: start;
  max-width: 92%;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
.assistant-message-user {
  justify-self: end;
  background: var(--el-color-primary-light-9);
}
</style>
