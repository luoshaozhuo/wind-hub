<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../../api/resource'
import type { Page } from '../../api/pages'
import type { Window } from '../../api/evaluations'
import { evaluationStamp } from '../../domain/evaluationAnalysis'
type Segment = {
  task_id: string
  target_id: string
  window: Window
  status: string
  event_count?: number
  pending_count: number
  samples: number
  reason: string
  checked_at: string
  algorithm: string
  violation_seconds: number
  energy_kwh: number
}
const props = defineProps<{
  farm: string
  level: string
  targets: string[]
  start: number
  end: number
}>()
const emit = defineEmits<{ select: [row: Segment] }>()
const open = ref(false)
function selectRow(row: Segment) {
  emit('select', row)
  open.value = false
}
const cursors = ref([''])
const params = computed(() => {
  const p = new URLSearchParams({
    farm_id: props.farm,
    from: new Date(props.start).toISOString(),
    to: new Date(props.end).toISOString(),
    target_scope: props.level,
    coverage_only: '1',
    page_size: '24',
  })
  for (const t of props.targets) p.append('target_ids', t)
  return p.toString()
})
watch(params, () => {
  cursors.value = ['']
})
const query = useQuery({
  queryKey: computed(
    () => ['evaluation-coverage', params.value, cursors.value[cursors.value.length - 1]] as const,
  ),
  enabled: computed(() => open.value && props.targets.length > 0),
  retry: false,
  queryFn: ({ queryKey: [, p, c], signal }) =>
    resource<Page<Segment>>(
      `evaluations?${p}${c ? '&cursor=' + encodeURIComponent(c) : ''}`,
      undefined,
      signal,
    ),
})
const page = query.data
const labels: Record<string, string> = {
  NO_DATA: '无数据',
  PARTIAL: '覆盖不足',
  UNAVAILABLE: '查询失败',
  PENDING: '等待观察',
  COMPLETE: '完整',
  BAD_QUALITY: '质量异常',
}
const reasons: Record<string, string> = {
  EMPTY_RANGE: '未查到样本',
  INVALID_SIGNAL: '信号无效',
  SAMPLE_GAP: '采样断档',
  TRIGGER_GAP: '触发信号断档',
  TASK_STOPPED: '任务已停止',
  PREDECESSOR: '等待前一时段恢复',
  BOUNDARY_GAP: '边界断档',
  OBSERVATION: '等待窗口或落库',
  WINDOW_GAP: '观察证据不全',
  MISSING_PREDECESSOR: '缺少前值',
}
function reload() {
  cursors.value = ['']
  void query.refetch()
}
</script>
<template>
  <el-button size="small" :disabled="!targets.length" @click="open = true">时段覆盖</el-button>
  <el-drawer
    v-model="open"
    title="评价覆盖与补查"
    size="min(1080px, 96vw)"
    append-to-body
    destroy-on-close
  >
    <div class="tools">
      <b>{{ targets.length }} 个对象 · {{ page?.total ?? '—' }} 个时段</b
      ><span>按触发时刻归属，未知不计为零</span
      ><el-button size="small" @click="reload">刷新</el-button>
    </div>
    <el-alert
      v-if="query.error.value"
      title="覆盖查询失败或数据已更新，请刷新。"
      type="warning"
      :closable="false"
    />
    <el-table
      v-else
      v-loading="query.isFetching.value"
      :data="page?.items ?? []"
      height="calc(100% - 100px)"
      empty-text="此范围暂无覆盖记录"
      size="small"
      stripe
    >
      <el-table-column label="时段起止" width="180"
        ><template #default="{ row }"
          >{{ evaluationStamp(row.window.start) }}<br />{{
            evaluationStamp(row.window.end)
          }}</template
        ></el-table-column
      >
      <el-table-column label="对象 / 任务" min-width="142" show-overflow-tooltip
        ><template #default="{ row }"
          ><b>{{ row.target_id }}</b
          ><br />{{ row.task_id }}</template
        ></el-table-column
      >
      <el-table-column label="覆盖状态" min-width="150"
        ><template #default="{ row }"
          ><el-tag size="small" :type="row.status === 'COMPLETE' ? 'success' : 'warning'">{{
            labels[row.status] ?? row.status
          }}</el-tag>
          <div>{{ reasons[row.reason] ?? row.reason }}</div></template
        ></el-table-column
      >
      <el-table-column prop="samples" label="有效采样" width="90" />
      <el-table-column label="触发 / 分段累计" min-width="140"
        ><template #default="{ row }"
          ><template v-if="row.algorithm === 'continuous'">{{
            row.status === 'COMPLETE'
              ? row.energy_kwh.toFixed(3) + ' kWh · ' + row.violation_seconds.toFixed(1) + ' s'
              : '未知'
          }}</template
          ><template v-else
            >{{
              row.event_count == null
                ? '未知'
                : row.event_count === 0
                  ? '无事件'
                  : row.event_count + ' 次'
            }}
            <div v-if="row.pending_count">待评价 {{ row.pending_count }}</div></template
          ></template
        ></el-table-column
      >
      <el-table-column label="核查时间" width="172"
        ><template #default="{ row }">{{
          evaluationStamp(row.checked_at)
        }}</template></el-table-column
      >
      <el-table-column width="86" fixed="right"
        ><template #default="{ row }"
          ><el-button
            v-if="row.event_count > row.pending_count"
            link
            type="primary"
            @click="selectRow(row)"
            >查看事件</el-button
          ></template
        ></el-table-column
      >
    </el-table>
    <div class="tools">
      <el-button :disabled="cursors.length === 1" @click="cursors.pop()">上一页</el-button>第
      {{ cursors.length }} 页<el-button
        :disabled="!page?.next_cursor"
        @click="page?.next_cursor && cursors.push(page.next_cursor)"
        >下一页</el-button
      >
    </div>
  </el-drawer>
</template>
<style scoped>
.tools {
  display: flex;
  align-items: center;
  gap: 14px;
  min-height: 48px;
}
.tools span {
  color: var(--el-text-color-secondary);
  flex: 1;
}
</style>
