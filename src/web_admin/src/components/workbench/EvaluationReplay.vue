<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../../api/resource'
import { readAll } from '../../api/pages'
import {
  replayInput,
  verdict,
  type Detail,
  type Summary,
  type ReplayStatus,
} from '../../api/evaluations'
import { feedback } from '../../composables/feedback'
import { confirmChange } from '../../composables/useEditGuard'

const props = defineProps<{ record: Detail }>()
const emit = defineEmits<{ adopted: [] }>()
const id = ref('')
const busy = ref(false)
const opinion = ref('')
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())
const { signal } = controller
const original = props.record.summary
const farm_id = original.key.farm_id
const states = {
  QUEUED: '排队中',
  RUNNING: '重算中',
  PARTIAL: '部分完成',
  FAILED: '失败',
  COMPLETED: '已完成',
}
const status = useQuery({
  queryKey: computed(() => ['replay', farm_id, id.value] as const),
  enabled: computed(() => !!id.value),
  gcTime: 0,
  retry: false,
  queryFn: async ({ queryKey: [, farm, batch], signal }) => {
    const data = await resource<ReplayStatus>(
      `replays/${encodeURIComponent(batch)}?${new URLSearchParams({ farm_id: farm })}`,
      undefined,
      signal,
    )
    if (data.key.farm_id !== farm || data.key.batch_id !== batch) throw Error('重算批次不匹配。')
    return data
  },
  refetchInterval: (q) =>
    ['QUEUED', 'RUNNING'].includes(q.state.data?.state ?? '') ? 1000 : false,
})
const batch = status.data
const results = useQuery({
  queryKey: computed(() => ['replay-results', farm_id, id.value, original.event_id] as const),
  enabled: computed(() => batch.value?.state === 'COMPLETED'),
  retry: false,
  gcTime: 0,
  queryFn: async ({ queryKey: [, farm, batch_id, event], signal }) => {
    const q = new URLSearchParams({
      farm_id: farm,
      batch_id,
      target_scope: original.target_scope,
      target_ids: original.target_id,
      from: original.window.start,
      to: original.window.end,
    })
    const rows = await readAll<Summary>(`evaluations?${q}`, signal)
    const same = rows.filter(
      (s) => s.event_id === event && s.key.farm_id === farm && s.batch_id === batch_id,
    )
    if (same.length !== 1) throw Error('未找到唯一同源候选，不能采用。')
    return same[0]!
  },
})
const candidate = results.data
async function start() {
  if (busy.value || id.value) return
  busy.value = true
  try {
    if (
      !(await confirmChange(
        '按原版本重算',
        original.target_id +
          ' · ' +
          original.rule_id +
          ' · ' +
          original.basis_version +
          '。仅生成候选，保留当前结果。',
        '重算',
      )) ||
      signal.aborted
    )
      return
    const receipt = await resource<ReplayStatus>('replays', replayInput(props.record), signal)
    if (receipt.key.farm_id !== farm_id || !receipt.key.batch_id) throw Error('重算回执无效。')
    id.value = receipt.key.batch_id
  } catch (e) {
    if (!signal.aborted) feedback.error((e as Error).message)
  } finally {
    busy.value = false
  }
}
async function adopt() {
  const row = candidate.value
  const note = opinion.value.trim()
  if (!row || !note || busy.value) return
  busy.value = true
  try {
    const path = `evaluations/${encodeURIComponent(row.key.result_id)}` as const
    const d = await resource<Detail>(
      `${path}?${new URLSearchParams({ farm_id })}`,
      undefined,
      signal,
    )
    const s = d.summary
    if (
      !d.can_review ||
      s.key.farm_id !== farm_id ||
      s.key.result_id !== row.key.result_id ||
      s.event_id !== original.event_id ||
      s.batch_id !== id.value ||
      !d.evidence_refs.length
    )
      throw Error('候选身份、证据或权限已变化。')
    if (
      !(await confirmChange(
        '采用重算结果',
        s.target_id +
          ' · ' +
          s.rule_id +
          '，由' +
          verdict(original.effective_verdict) +
          '改为' +
          verdict(s.effective_verdict) +
          '。后续统计将使用此候选，保留原结果。',
        '采用并追加复核',
      )) ||
      signal.aborted
    )
      return
    await resource(
      `${path}/reviews`,
      {
        farm_id,
        expected_selected_result_id: original.key.result_id,
        previous_review_id: d.reviews[d.reviews.length - 1]?.review_id,
        verdict: s.effective_verdict,
        opinion: note,
        evidence_refs: d.evidence_refs,
      },
      signal,
    )
    if (!signal.aborted) {
      feedback.success('已采用重算结果。')
      emit('adopted')
    }
  } catch (e) {
    if (!signal.aborted) feedback.error((e as Error).message)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section>
    <h3 class="app-panel-title">原版本重算</h3>
    <el-button v-if="!id" :loading="busy" @click="start">生成重算候选</el-button>
    <template v-else>
      <p>批次 {{ id }} · {{ batch ? (states[batch.state] ?? '不可判') : '查询中' }}</p>
      <p v-if="batch?.reason">{{ batch.reason }}</p>
      <p v-for="g in batch?.gaps" :key="g.start">缺段 {{ g.start }} — {{ g.end }}</p>
      <el-button v-if="status.isError.value" @click="status.refetch()">重新查证批次</el-button>
      <el-button v-if="results.isError.value" @click="results.refetch()"
        >{{ results.error.value?.message }} · 重查候选</el-button
      >
      <template v-if="candidate && batch?.state === 'COMPLETED' && !results.isError.value">
        <p>
          当前 {{ verdict(original.effective_verdict) }} · 候选
          {{ verdict(candidate.effective_verdict) }} · {{ candidate.reason }}
        </p>
        <p v-for="m in candidate.metrics" :key="m.name">
          {{ m.name }} {{ m.value ?? '—' }} {{ m.unit }} · {{ m.quality }}
        </p>
        <el-input v-model="opinion" placeholder="采用理由" maxlength="1000" :disabled="busy" />
        <el-button type="primary" :loading="busy" :disabled="!opinion.trim()" @click="adopt"
          >采用重算结果</el-button
        >
      </template>
    </template>
  </section>
</template>
