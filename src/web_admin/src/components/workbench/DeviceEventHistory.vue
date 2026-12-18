<script setup lang="ts">
import { computed, ref, onBeforeUnmount } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../../api/resource'
import { API_BASE } from '../../api/client'
import { readAll } from '../../api/pages'
import { feedback } from '../../composables/feedback'
import { formatTimestamp } from '../../utils/format'
type EventRow = {
  id: string
  farm_id: string
  device_id: string
  occurred_at: string
  message: string
  acknowledged_at: string | null
  recovered_at: string | null
  recording_id: string | null
  version: number
}
type Recording = {
  id: string
  device_id: string
  from: string
  to: string
  gaps: string[]
  file_id: string
  sha256: string
  expires_at: string
}
const props = defineProps<{ farm: string; device: string; busy: boolean }>()
const emit = defineEmits<{ ack: [event: EventRow] }>()
const visible = ref(false)
const kind = ref<'alarms' | 'faults'>('alarms')
const outstanding = ref(false)
const recording = ref('')
const scope = computed(() => new URLSearchParams({ farm_id: props.farm }))
const events = useQuery({
  queryKey: computed(
    () => ['events', props.farm, props.device, kind.value, outstanding.value] as const,
  ),
  enabled: visible,
  queryFn: ({ queryKey: [, farm, device, type, only], signal }) => {
    const q = new URLSearchParams({ farm_id: farm, device_ids: device })
    if (only) q.set(type === 'alarms' ? 'acknowledged' : 'recovered', 'false')
    return readAll<EventRow>(type + '?' + q, signal)
  },
  refetchInterval: 1000,
  retry: false,
  gcTime: 0,
})
const metadata = useQuery({
  queryKey: computed(() => ['recording', props.farm, props.device, recording.value] as const),
  enabled: computed(() => !!recording.value && visible.value),
  queryFn: async ({ queryKey: [, farm, device, id], signal }) => {
    const result = await resource<Recording>(
      'recordings/' + encodeURIComponent(id) + '?' + new URLSearchParams({ farm_id: farm }),
      undefined,
      signal,
    )
    if (result.device_id !== device || result.id !== id) throw Error('录波对象不匹配。')
    return result
  },
  retry: false,
  gcTime: 0,
})
const clip = metadata.data
const downloading = ref(false)
let controller: AbortController | undefined
function close() {
  controller?.abort()
  recording.value = ''
}
onBeforeUnmount(close)
async function download() {
  const file = clip.value
  if (!file || downloading.value) return
  if (!(Date.parse(file.expires_at) > Date.now())) {
    feedback.warning('下载已过期，正在更新录波信息。')
    await metadata.refetch()
    return
  }
  downloading.value = true
  controller = new AbortController()
  try {
    const response = await fetch(
      API_BASE + '/api/v1/files/' + encodeURIComponent(file.file_id) + '?' + scope.value,
      {
        credentials: 'include',
        redirect: 'error',
        cache: 'no-store',
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]),
      },
    )
    if (!response.ok) throw Error('无法下载录波，请核对权限和有效期。')
    const blob = await response.blob()
    const digest = await crypto.subtle.digest('SHA-256', await blob.arrayBuffer())
    if (
      Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('') !==
      file.sha256
    )
      throw Error('录波文件校验失败。')
    if (controller.signal.aborted || file !== clip.value) return
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download =
      'recording-' + props.device + (blob.type.startsWith('text/csv') ? '.csv' : '.bin')
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  } catch (e) {
    if (!controller.signal.aborted) feedback.error((e as Error).message)
  } finally {
    downloading.value = false
  }
}
const stamp = (value: string | null) => (value ? formatTimestamp(new Date(value)) : '—')
</script>
<template>
  <el-button link type="primary" @click="visible = true">查询告警、故障与录波</el-button>
  <el-dialog
    v-model="visible"
    append-to-body
    width="min(920px,94vw)"
    :title="device + ' · 事件记录'"
    @close="close"
  >
    <div class="event-controls">
      <el-radio-group v-model="kind" @change="close"
        ><el-radio-button value="alarms">告警</el-radio-button
        ><el-radio-button value="faults">故障</el-radio-button></el-radio-group
      >
      <el-checkbox v-model="outstanding" @change="close">{{
        kind === 'alarms' ? '仅未确认' : '仅未恢复'
      }}</el-checkbox>
    </div>
    <el-result v-if="events.isError.value" icon="warning" :title="events.error.value?.message"
      ><template #extra
        ><el-button @click="events.refetch()">重新读取</el-button></template
      ></el-result
    >
    <el-table
      v-else
      v-loading="events.isLoading.value"
      :data="events.data.value ?? []"
      height="44vh"
      row-key="id"
      empty-text="没有符合条件的记录"
    >
      <el-table-column label="发生时间" width="185"
        ><template #default="{ row }">{{ stamp(row.occurred_at) }}</template></el-table-column
      >
      <el-table-column prop="message" label="事件" min-width="180" show-overflow-tooltip />
      <el-table-column :label="kind === 'alarms' ? '确认时间' : '恢复时间'" width="185"
        ><template #default="{ row }">{{
          stamp(kind === 'alarms' ? row.acknowledged_at : row.recovered_at)
        }}</template></el-table-column
      >
      <el-table-column label="操作" width="130"
        ><template #default="{ row }">
          <el-button
            v-if="kind === 'alarms' && !row.acknowledged_at"
            link
            type="primary"
            :disabled="busy"
            @click="emit('ack', row)"
            >确认告警</el-button
          >
          <el-button
            v-if="row.recording_id"
            link
            type="primary"
            @click="recording = row.recording_id"
            >录波</el-button
          >
        </template></el-table-column
      >
    </el-table>
    <template v-if="recording">
      <p v-if="metadata.isError.value">{{ metadata.error.value?.message }}</p>
      <div v-else-if="clip" class="event-controls">
        <span>{{ stamp(clip.from) }} 至 {{ stamp(clip.to) }} · {{ clip.gaps.length }} 处缺测</span>
        <el-button :loading="downloading" @click="download">下载录波</el-button>
      </div>
      <el-skeleton v-else :rows="1" animated />
    </template>
  </el-dialog>
</template>
<style scoped>
.event-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 1rem;
  padding-block: 0.5rem;
}
</style>
