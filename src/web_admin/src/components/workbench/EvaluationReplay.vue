<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import type { EvaluationTask, Operation } from '../../api/evaluations'
import { resource } from '../../api/resource'
import { feedback } from '../../composables/feedback'
import { confirmChange } from '../../composables/useEditGuard'
const { farm } = defineProps<{ farm: string }>()
const client = useQueryClient()
const opened = ref(false),
  busy = ref(false),
  id = ref(''),
  targets = ref<string[]>([])
const range = ref<[Date, Date]>()
const preview = ref<Operation>()
const params = new URLSearchParams({ farm_id: farm })
const tasks = useQuery({
  queryKey: ['evaluation-tasks', farm],
  enabled: opened,
  retry: false,
  queryFn: ({ signal }) =>
    resource<{ items: EvaluationTask[]; version: string }>(
      `evaluation-tasks?${params}`,
      undefined,
      signal,
    ),
})
const selected = computed(() => tasks.data.value?.items.find((t) => t.id === id.value))
watch(id, () => (targets.value = []))
const active = ['RUNNING', 'PAUSED', 'QUEUED']
const operations = useQuery<{ items: Operation[] }>({
  queryKey: ['evaluation-operations', farm],
  enabled: opened,
  retry: false,
  refetchInterval: (q) =>
    q.state.data?.items.some((op) => active.includes(op.state)) ? 1500 : false,
  queryFn: ({ signal }) =>
    resource<{ items: Operation[] }>(`evaluation-operations?${params}`, undefined, signal),
})
watch(operations.data, (now, old) => {
  if (
    now?.items.some(
      (op) =>
        !active.includes(op.state) &&
        old?.items.some(
          (prev) => prev.key.operation_id === op.key.operation_id && active.includes(prev.state),
        ),
    )
  )
    void refresh()
})
async function refresh() {
  await Promise.all(
    ['evaluations', 'evaluation', 'statistics', 'evaluation-statistics'].map((key) =>
      client.invalidateQueries({ queryKey: [key] }),
    ),
  )
}
async function send(action: '历史重算' | '删除结果' | '临时试算') {
  const task = selected.value
  if (!task || !range.value || busy.value || !targets.value.length) return
  const [a, b] = range.value
  if (!(a < b && b.getTime() <= Date.now())) {
    feedback.error('请选择已结束的历史时间范围。')
    return
  }
  const body = {
    farm_id: farm,
    version: tasks.data.value?.version,
    task_id: task.id,
    scope: {
      farm_id: farm,
      target_scope: task.level,
      target_ids: [...targets.value],
      window: { start: a.toISOString(), end: b.toISOString() },
    },
    ...(action === '删除结果' ? {} : { persist: action === '历史重算' }),
  }
  busy.value = true
  try {
    if (
      !(await confirmChange(
        action,
        `${task.id} · ${body.scope.target_ids.join('、')} · ${a.toLocaleString()} 至 ${b.toLocaleString()}（不含）。${action === '历史重算' ? '按段覆盖已有记录，已完成段不可撤销。' : action === '删除结果' ? '删除后无法撤销。' : '试算结果不入库。'}`,
        action,
      ))
    )
      return
    await resource(action === '删除结果' ? 'evaluation-deletions' : 'replays', body)
    feedback.success('操作已受理。')
    await operations.refetch()
    await refresh()
  } catch (e) {
    feedback.error((e as Error).message)
  } finally {
    busy.value = false
  }
}
async function act(row: Operation, cancel: boolean) {
  const key = encodeURIComponent(row.key.operation_id)
  try {
    if (cancel) {
      if (!(await confirmChange('取消操作', '已提交的区段会保留。', '取消操作'))) return
      await resource(`evaluation-operations/${key}/cancel`, { farm_id: farm })
      await operations.refetch()
    } else preview.value = await resource<Operation>(`evaluation-operations/${key}?${params}`)
  } catch (e) {
    feedback.error((e as Error).message)
  }
}
</script>
<template>
  <el-button size="small" @click="opened = true">历史操作</el-button>
  <el-drawer
    v-model="opened"
    title="历史操作"
    size="min(920px, 96vw)"
    append-to-body
    @closed="preview = undefined"
  >
    <el-alert
      v-if="tasks.error.value || operations.error.value"
      type="error"
      :title="String(tasks.error.value || operations.error.value)"
      :closable="false"
    />
    <el-form label-position="top" :disabled="busy">
      <el-form-item label="已发布评价任务"
        ><el-select v-model="id"
          ><el-option v-for="t in tasks.data.value?.items" :key="t.id" :value="t.id" /></el-select
      ></el-form-item>
      <el-form-item label="评价对象"
        ><el-select v-model="targets" multiple filterable collapse-tags clearable
          ><el-option
            v-for="target in selected?.targets"
            :key="target"
            :value="target" /></el-select
        ><el-button link @click="targets = [...(selected?.targets ?? [])]"
          >全选当前任务对象</el-button
        ></el-form-item
      >
      <el-form-item label="事件起始时间范围（不含结束时刻）"
        ><el-date-picker v-model="range" type="datetimerange"
      /></el-form-item>
      <el-button
        v-for="action in ['临时试算', '历史重算', '删除结果'] as const"
        :key="action"
        :disabled="!range || !targets.length || !selected"
        :type="action === '删除结果' ? 'danger' : action === '历史重算' ? 'primary' : 'default'"
        @click="send(action)"
        >{{ action }}</el-button
      >
    </el-form>
    <h3>操作记录 <el-button link @click="operations.refetch()">刷新</el-button></h3>
    <el-table :data="operations.data.value?.items ?? []" max-height="360" show-overflow-tooltip>
      <el-table-column label="任务 / 类型" min-width="140"
        ><template #default="{ row }"
          >{{ row.request.task_id }} ·
          {{
            row.method === 'DeleteResults' ? '删除' : row.request.persist ? '重算' : '试算'
          }}</template
        ></el-table-column
      >
      <el-table-column label="对象和区间" min-width="150"
        ><template #default="{ row }"
          >{{ row.request.scope.target_ids.join('、') }} {{ row.request.scope.window.start }} —
          {{ row.request.scope.window.end }}</template
        ></el-table-column
      >
      <el-table-column label="状态" width="135">
        <template #default="{ row }">{{
          row.state === 'QUEUED' ? '排队第 ' + row.queue_position + ' 位' : row.state
        }}</template>
      </el-table-column>
      <el-table-column label="完成段数"
        ><template #default="{ row }"
          >{{ row.completed_segments }} / {{ row.total_segments }}</template
        ></el-table-column
      >
      <el-table-column label="删除 / 写入"
        ><template #default="{ row }"
          >{{ row.removed }} / {{ row.written }}</template
        ></el-table-column
      >
      <el-table-column prop="reason" label="原因" />
      <el-table-column label="操作"
        ><template #default="{ row }"
          ><el-button v-if="active.includes(row.state)" link @click="act(row, true)">取消</el-button
          ><el-button v-else-if="!row.request.persist" link @click="act(row, false)"
            >查看</el-button
          ></template
        ></el-table-column
      >
    </el-table>
    <template v-if="preview"
      ><h3>试算结果</h3>
      <p v-if="preview.reason">{{ preview.reason }}</p>
      <el-table :data="preview.preview ?? []" max-height="280"
        ><el-table-column prop="target_id" label="对象" /><el-table-column
          prop="window.start"
          label="时间"
          width="230"
        /><el-table-column prop="original_verdict" label="判定" /><el-table-column
          prop="sample_count"
          label="有效样本"
        /><el-table-column
          prop="algorithm_hash"
          label="算法摘要"
          show-overflow-tooltip
        /><el-table-column label="指标" min-width="200"
          ><template #default="{ row }"
            ><div v-for="m in row.metrics" :key="m.name">
              {{ m.name }} {{ m.value ?? '—' }} {{ m.unit }}
            </div></template
          ></el-table-column
        ></el-table
      ></template
    >
  </el-drawer>
</template>
