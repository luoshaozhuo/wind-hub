<script setup lang="ts">
import { zoomTimeRange } from '../../domain/sampleRange'
import { duration, metricName, conditionText } from '../../domain/evaluationAnalysis'
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import type { EChartsOption, LineSeriesOption } from 'echarts'
import { resource } from '../../api/resource'
import { readPolicies } from '../../api/policies'
import { queryHistory } from '../../api/history'
import { verdict, type Summary, type Detail } from '../../api/evaluations'
import { rows, withDb } from '../../native-config/database'
import { nativeDraft } from '../../native-config/store'
import { baseChartOption } from '../../utils/chartTheme'
import { darkTheme } from '../../composables/theme'
import ControlJourney from './ControlJourney.vue'
import WorkbenchChart from './WorkbenchChart.vue'
const props = defineProps<{ row: Summary; farm: string }>()
const common = { retry: false, gcTime: 0, refetchOnWindowFocus: false }
const detail = useQuery({
  ...common,
  queryKey: computed(() => ['evaluation', props.farm, props.row.key.result_id]),
  queryFn: async ({ signal }) => {
    const item = await resource<Detail>(
      `evaluations/${encodeURIComponent(props.row.key.result_id)}?${new URLSearchParams({ farm_id: props.farm })}`,
      undefined,
      signal,
    )
    if (
      item.summary.key.farm_id !== props.farm ||
      item.summary.key.result_id !== props.row.key.result_id
    )
      throw Error('评价身份不一致，请刷新。')
    return item
  },
})
const record = detail.data
const hash = computed(() => nativeDraft.value?.hash)
const mapping = useQuery({
  ...common,
  queryKey: computed(() => ['evaluation-map', props.farm, hash.value]),
  enabled: computed(() => !!hash.value),
  queryFn: ({ signal }) => readPolicies(props.farm, hash.value!, signal),
})
type Binding = { role: string; business_point_id: string; device_id: string; max_gap_ms: number }
const catalog = useQuery({
  ...common,
  queryKey: computed(() => ['evaluation-points', props.farm, hash.value]),
  enabled: computed(() => !!hash.value),
  queryFn: () =>
    withDb(nativeDraft.value!, (db) =>
      rows(db, 'SELECT name,description FROM pt_business_point ORDER BY name').map((p) => ({
        value: String(p.name),
        label: String(p.description || p.name) + ' · ' + p.name,
      })),
    ),
})
const taskSignals = computed(() => {
  const s = record.value?.summary
  if (!s) return []
  const task = mapping.data.value?.items.find(
    (p) => p.kind === 'evaluation' && p.id === s.task_id && p.spec.rule_id === s.rule_id,
  )
  const list = task?.spec.signal_bindings as Binding[] | undefined
  return Array.isArray(list) ? list : []
})
const sources = computed(() =>
  props.row.target_scope === 'DEVICE'
    ? [props.row.target_id]
    : [...new Set(taskSignals.value.map((b) => b.device_id))],
)
const journey = ref(false)
const chosenDevice = ref('')
const device = computed(() => chosenDevice.value || sources.value[0])
const defaults = computed(() => taskSignals.value.filter((b) => b.device_id === device.value))
const custom = ref<string[]>()
const pointIds = computed({
  get: () =>
    custom.value ?? [...new Set(defaults.value.map((b) => b.business_point_id))].slice(0, 6),
  set: (v: string[]) => (custom.value = v),
})
const options = computed(() => {
  const points = new Map((catalog.data.value ?? []).map((p) => [p.value, p.label]))
  for (const b of defaults.value)
    if (!points.has(b.business_point_id)) points.set(b.business_point_id, b.business_point_id)
  return [...points].map(([value, label]) => ({ value, label }))
})
const bindings = computed(() =>
  pointIds.value.map((id) => {
    const found = defaults.value.filter((b) => b.business_point_id === id)
    return found.length === 1
      ? found[0]
      : { business_point_id: id, role: '', device_id: device.value, max_gap_ms: 0 }
  }),
)
const confirmed = ref('')
const verified = computed(() => !!hash.value && hash.value === record.value?.config_hash)
const span = computed(() => ({
  from: Date.parse(props.row.window.start) - 30000,
  to: Date.parse(props.row.observed_end ?? props.row.window.end) + 30000,
}))
const history = useQuery({
  ...common,
  queryKey: computed(() => [
    'ee-history',
    props.farm,
    props.row.key.result_id,
    hash.value,
    record.value?.summary.window,
    bindings.value,
  ]),
  enabled: computed(
    () =>
      !!record.value &&
      !!device.value &&
      !!bindings.value.length &&
      (verified.value || confirmed.value === hash.value),
  ),
  queryFn: ({ signal }) => {
    return queryHistory(
      {
        farm: props.farm,
        deviceId: device.value,
        pointIds: bindings.value.map((b) => b.business_point_id),
        startTime: new Date(span.value.from).toISOString(),
        endTime: new Date(span.value.to).toISOString(),
      },
      signal,
    )
  },
})
const samples = history.data
const names: Record<string, string> = { target: '目标功率', actual: '实测功率', wind: '风速' }

const lines = computed(() =>
  bindings.value.flatMap((b) => {
    const s = samples.value?.series.find((x) => x.pointId === b.business_point_id)
    if (!s) return []
    const unit = s.unit.toLowerCase()
    const scale = ['watt', 'w'].includes(unit) ? 0.001 : 1
    const data: [number, number | null][] = []
    for (const p of s.rows) {
      const t = Date.parse(p.time)
      const prev = data[data.length - 1]
      if (prev && b.max_gap_ms && t - prev[0] > b.max_gap_ms) data.push([prev[0] + 1, null])
      data.push([t, p.quality === 'GOOD' && typeof p.value === 'number' ? p.value * scale : null])
    }
    return [
      {
        role: b.role,
        name:
          names[b.role] ??
          options.value.find((p) => p.value === s.pointId)?.label.split(' · ')[0] ??
          s.pointId,
        point: s.pointId,
        unit: ['w', 'watt', 'kilowatt', 'kw'].includes(unit)
          ? 'kW'
          : unit === 'meter_per_second'
            ? 'm/s'
            : s.unit,
        data,
      },
    ]
  }),
)
const plot = computed(() => {
  const arr = lines.value.map((l) => ({ ...l, axis: l.unit || l.point }))
  const target = arr.find((l) => l.role === 'target'),
    actual = arr.find((l) => l.role === 'actual')
  if (target && actual && target.unit && target.unit === actual.unit) {
    const values = new Map(target.data)
    arr.push({
      name: '偏差',
      role: 'diff',
      unit: target.unit,
      point: '实测减目标',
      axis: '偏差 ' + target.unit,
      data: actual.data.map(([t, y]) => {
        const x = values.get(t)
        return [t, x == null || y == null ? null : Number((y - x).toFixed(4))]
      }),
    })
  }
  return arr
})
const axes = computed(() => [...new Set(plot.value.map((l) => l.axis))])
const cursor = ref<number>()
const zoom = ref({ start: 0, end: 100 })
watch(plot, () => {
  zoom.value = { start: 0, end: 100 }
  cursor.value = undefined
})
const extent = computed(() => zoomTimeRange(span.value, zoom.value))
const clock = (t: number) =>
  new Date(t).toLocaleTimeString('sv-SE') +
  '.' +
  String(new Date(t).getMilliseconds()).padStart(3, '0')
const summary = computed(() =>
  plot.value.map((l) => {
    const { from, to } = extent.value
    let min = Infinity,
      max = -Infinity,
      count = 0
    for (const [time, v] of l.data)
      if (time >= from && time <= to && v != null && Number.isFinite(v)) {
        min = Math.min(min, v)
        max = Math.max(max, v)
        count++
      }
    const display = (n: number) => (count ? n.toFixed(2) : '—')
    const lookup = new Map(l.data)
    return {
      label: l.name + ' (' + l.unit + ')',
      count,
      min: display(min),
      max: display(max),
      lookup,
    }
  }),
)
const values = computed(() =>
  summary.value.map((l) => ({
    ...l,
    reading: cursor.value == null ? '—' : (l.lookup.get(cursor.value)?.toFixed(2) ?? '—'),
  })),
)
const chart = computed<EChartsOption>(() => {
  const text = darkTheme.value ? '#a4bed2' : '#567087'
  const split = darkTheme.value ? '#294760' : '#e4eaf1'
  const base = baseChartOption()
  const axesList = axes.value
  const window = props.row.window
  const series: LineSeriesOption[] = plot.value.map((l) => {
    const i = axesList.indexOf(l.axis)
    return {
      name: l.name,
      type: 'line',
      symbol: 'none',
      connectNulls: false,
      xAxisIndex: i,
      yAxisIndex: i,
      step: l.role === 'target' ? 'end' : false,
      lineStyle: { width: 1.8, type: l.role === 'target' ? 'dashed' : 'solid' },
      data: l.data,
      markArea: {
        silent: true,
        itemStyle: { color: 'rgba(232,137,64,0.13)' },
        data: [
          [
            {
              xAxis: Date.parse(window.start),
              itemStyle: {
                color: darkTheme.value ? 'rgba(85,177,255,0.2)' : 'rgba(36,129,221,0.13)',
              },
            },
            { xAxis: Date.parse(props.row.observed_end ?? window.end) },
          ],
          ...(record.value?.gaps ?? []).map((g): [{ xAxis: number }, { xAxis: number }] => [
            { xAxis: Date.parse(g.start) },
            { xAxis: Date.parse(g.end) },
          ]),
        ],
      },
    }
  })
  return {
    ...base,
    tooltip: { ...base.tooltip, renderMode: 'richText' },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    legend: { type: 'scroll', top: 0, textStyle: { color: text } },
    grid: axesList.map((_, i) => ({ left: 68, right: 28, top: 54 + i * 136, height: 102 })),
    xAxis: axesList.map((_, i) => ({
      gridIndex: i,
      type: 'time',
      min: span.value.from,
      max: span.value.to,
      axisLabel: {
        show: i === axesList.length - 1,
        color: text,
        hideOverlap: true,
        formatter: '{HH}:{mm}:{ss}',
      },
      splitLine: { show: false },
    })),
    yAxis: axesList.map((unit, i) => ({
      gridIndex: i,
      type: 'value',
      scale: true,
      splitNumber: 3,
      name:
        (
          { revolution_per_minute: 'rpm', degree: '°', hertz: 'Hz', kilovar: 'kvar' } as Record<
            string,
            string
          >
        )[unit] ?? unit,
      nameGap: 7,
      nameTextStyle: { color: text, align: 'left' },
      axisLabel: { color: text, hideOverlap: true },
      splitLine: { lineStyle: { color: split } },
    })),
    dataZoom: [
      { type: 'inside', xAxisIndex: axesList.map((_, i) => i) },
      {
        id: 'ee-window',
        type: 'slider',
        height: 18,
        bottom: 5,
        xAxisIndex: axesList.map((_, i) => i),
      },
    ],
    series,
  }
})
const rule = computed(() =>
  mapping.data.value?.items.find((p) => p.kind === 'rule' && p.id === props.row.rule_id),
)
const basis = computed(() =>
  mapping.data.value?.items.find((p) => p.kind === 'basis' && p.id === rule.value?.spec.basis_id),
)
const standard = computed(() =>
  verified.value && basis.value?.spec.version === props.row.basis_version ? basis.value : undefined,
)
const criteria = computed(() =>
  standard.value
    ? conditionText(rule.value?.spec.thresholds as Parameters<typeof conditionText>[0])
    : '',
)
const coverage = computed(() =>
  Number(props.row.expected_count) > 0
    ? ((100 * Number(props.row.sample_count)) / Number(props.row.expected_count)).toFixed(1) + '%'
    : '—',
)
const checks = computed(() => [
  ...(record.value?.conditions ?? []).map((m) => ({ ...m, category: '条件' })),
  ...(record.value?.timing_evidence ?? []).map((m) => ({ ...m, category: '时序' })),
  ...(record.value?.summary.metrics ?? []).map((m) => ({ ...m, category: '指标' })),
])
const quality = (s: string) =>
  (
    ({ good: '有效', bad: '无效', unavailable: '不可用', estimated: '估算' }) as Record<
      string,
      string
    >
  )[s?.toLowerCase()] ??
  (s || '—')
</script>
<template>
  <div class="trace">
    <div class="facts">
      <div>
        <small
          >{{ row.target_id }} ·
          {{
            row.event_type === 'tracking'
              ? '阶跃跟踪'
              : row.event_type === 'continuous'
                ? '连续评价'
                : row.event_type
          }}</small
        ><b :class="row.effective_verdict === 'FAIL' ? 'bad' : ''">{{
          verdict(row.effective_verdict)
        }}</b
        ><span>{{ row.reason }}</span>
      </div>
      <div>
        <small>评价窗口 · {{ duration(row) }}</small
        ><b>{{ new Date(row.window.start).toLocaleString('sv-SE') }}</b
        ><span
          >至 {{ row.ongoing ? '进行中' : new Date(row.window.end).toLocaleString('sv-SE') }}</span
        >
      </div>
      <div>
        <small>有效样本 / 预期样本</small
        ><b>{{ row.sample_count }} / {{ row.expected_count ?? '—' }}</b
        ><span>覆盖率 {{ coverage }} · 缺口 {{ record?.gaps.length ?? '—' }} 段</span>
      </div>
      <div>
        <small>结果来源 · {{ row.source === 'ONLINE' ? '在线评价' : row.source }}</small
        ><b>{{ row.algorithm_id || row.rule_id }} · {{ record?.algorithm_version || '—' }}</b
        ><span>数据质量 {{ quality(row.quality ?? '') }}</span>
      </div>
    </div>
    <el-alert
      v-if="detail.error.value"
      :title="detail.error.value.message"
      type="error"
      :closable="false"
    />
    <template v-if="record">
      <div class="columns">
        <section class="results">
          <strong>评价依据与规则</strong>
          <dl>
            <dt>评价标准</dt>
            <dd>
              {{ standard?.spec.title ?? '历史标准名称未核实' }} · 版本
              {{ row.basis_version }}
            </dd>
            <dt>适用条款</dt>
            <dd>{{ record.clause_id || '—' }}</dd>
            <dt>评价规则</dt>
            <dd>{{ row.rule_id }} · {{ row.task_id }}</dd>
            <template v-if="criteria"
              ><dt>合格条件</dt>
              <dd>{{ criteria }}</dd></template
            >
            <dt>判定结果</dt>
            <dd>
              原判 {{ verdict(row.original_verdict) }} · 生效 {{ verdict(row.effective_verdict) }}
            </dd>
            <template v-if="record.estimated_amount_decimal"
              ><dt>估算金额</dt>
              <dd>{{ record.estimated_amount_decimal }} {{ record.currency }}</dd></template
            >
          </dl>
          <strong>判定条件与评价指标</strong>
          <el-table :data="checks" size="small" show-overflow-tooltip max-height="460">
            <el-table-column label="类别" prop="category" width="56" />
            <el-table-column label="名称" min-width="105"
              ><template #default="{ row: m }"
                ><span :title="m.name">{{ metricName(m.name) }}</span></template
              ></el-table-column
            >
            <el-table-column label="数值" min-width="108"
              ><template #default="{ row: m }">{{
                m.value == null
                  ? '—'
                  : Number(m.value.toPrecision(7)) + (m.unit === '1' ? '' : ' ' + m.unit)
              }}</template></el-table-column
            >
            <el-table-column label="阈值" width="70"
              ><template #default="{ row: m }">{{ m.threshold ?? '—' }}</template></el-table-column
            >
            <el-table-column label="判定 / 质量" min-width="96"
              ><template #default="{ row: m }"
                ><span
                  :class="{ bad: m.verdict === 'FAIL' }"
                  :title="[m.reason, m.observed_at, quality(m.quality)].filter(Boolean).join(' · ')"
                  >{{ m.verdict ? verdict(m.verdict) : quality(m.quality) }}</span
                ></template
              ></el-table-column
            >
          </el-table>
          <small>阈值与判定按事件记录展示。未返回判定时显示数据质量。</small>
          <details>
            <summary>依据、归因与数据缺口</summary>
            <p>
              任务 {{ row.task_id }} · 规则 {{ row.rule_id }} · 版本 {{ row.basis_version }} · 来源
              {{ row.source }}
            </p>
            <p>
              原判 {{ verdict(row.original_verdict) }} · 算法 {{ record.algorithm_version }} ·
              {{ row.algorithm_hash }}
            </p>
            <p>配置 {{ record.config_hash }}</p>
            <p>
              周期 {{ record.cycle_ids.join('、') || '—' }} · 证据
              {{ record.evidence_refs.join('、') || '—' }}
            </p>
            <p v-if="record.estimated_amount_decimal">
              估算金额 {{ record.estimated_amount_decimal }} {{ record.currency }}
            </p>
            <p>
              指令 {{ record.command_ids.join('、') || '—' }} · 请求
              {{ record.request_ids.join('、') || '—' }}
            </p>
            <p v-for="g in record.gaps" :key="g.start">{{ g.start }} — {{ g.end }}</p>
            <p>结果 {{ row.key.result_id }} · 事件 {{ row.event_id }} · 批次 {{ row.batch_id }}</p>
            <p v-if="row.trial_id">试验 {{ row.trial_id }} · 第 {{ row.round_index }} 轮</p>
            <p>
              计算时间 {{ row.computed_at || '—' }} ·
              {{ record.replay_available ? '支持回放' : '回放不可用' }}
            </p>
          </details>
        </section>
        <section class="curves">
          <div class="trace-head">
            <strong>历史时序</strong>
            <el-button v-if="device" @click="journey = !journey">{{
              journey ? '收起追溯' : '控制链路追溯'
            }}</el-button>
            <el-select
              v-if="sources.length > 1"
              v-model="chosenDevice"
              :placeholder="device"
              style="width: 140px"
              @change="custom = undefined"
              ><el-option v-for="d in sources" :key="d" :value="d"
            /></el-select>
            <el-button link type="primary" @click="custom = undefined">恢复任务测点</el-button>
          </div>
          <ControlJourney
            v-if="journey && device"
            :key="device"
            :initial="record.command_ids.length === 1 ? record.command_ids[0] : ''"
            :scope="{
              farm,
              device,
              start: span.from,
              end: span.to,
            }"
          />
          <el-select-v2
            v-model="pointIds"
            aria-label="追溯测点"
            placeholder="搜索业务测点，最多选择 6 项"
            :options="options"
            multiple
            filterable
            clearable
            :multiple-limit="6"
          />
          <div v-if="catalog.error.value" class="app-caption">
            工作库测点目录不可用，仅显示任务绑定。
          </div>
          <el-skeleton
            v-if="mapping.isFetching.value || history.isFetching.value"
            animated
            :rows="5"
          />
          <el-alert
            v-else-if="!device || !bindings.length"
            type="info"
            :closable="false"
            :title="!device ? '未找到对应的采样设备。' : '请选择本次追溯要对照的测点。'"
          />
          <el-alert
            v-else-if="history.error.value"
            type="warning"
            :closable="false"
            :title="'历史时序不可用 · ' + history.error.value.message"
            ><el-button link @click="history.refetch()">重试</el-button></el-alert
          >
          <template v-else-if="samples?.rowCount">
            <small>蓝色底纹为事件时段，橙色为数据缺口。前后各展示 30 秒原始采样。</small>
            <WorkbenchChart
              :option="chart"
              label="事件历史时序"
              :style="{ height: axes.length * 136 + 83 + 'px' }"
              range-slider-id="ee-window"
              @zoom-range="zoom = $event"
              link-time-cursor
              @time-cursor="cursor = $event"
            />

            <div class="reads">
              <strong>选区读数</strong>
              <span>{{ clock(extent.from) }} — {{ clock(extent.to) }}</span>
              <el-table :data="values" size="small" show-overflow-tooltip>
                <el-table-column prop="label" label="变量与单位" min-width="114" />
                <el-table-column prop="count" label="有效点" width="65" />
                <el-table-column prop="min" label="最小值" width="70" />
                <el-table-column prop="max" label="最大值" width="70" />
                <el-table-column prop="reading" label="游标" width="70" />
              </el-table>
              <small>{{
                cursor ? '游标 ' + clock(cursor) : '悬停查看同刻数值，拖动图底滑块统计选区。'
              }}</small>
            </div>
            <div
              v-if="!samples.complete || lines.some((l) => !l.data.some((p) => p[1] != null))"
              class="app-caption"
            >
              部分测点缺少有效数值或历史数据不完整。
            </div>
            <div class="app-caption">
              {{ verified ? '历史回读' : '当前绑定参考曲线 · 原配置未核实' }} ·
              {{ samples.complete ? '已读取全部返回页' : '历史数据不完整' }} · 缺口
              {{ record.gaps.length }} 段 · 自选测点仅供对照，偏差为同刻实测减目标
            </div>
          </template>
          <el-empty v-else-if="samples" description="事件范围内无历史样本" :image-size="48" />
          <el-alert
            v-else
            type="warning"
            title="工作库与事件配置摘要未能匹配，仅可按当前测点对照。"
            :closable="false"
            ><el-button link @click="confirmed = hash ?? ''">加载参考曲线</el-button></el-alert
          >
        </section>
      </div>
    </template>
  </div>
</template>
<style scoped>
.facts,
.columns {
  display: grid;
  gap: 12px;
}
.facts {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.facts > div,
.results,
.curves {
  background: var(--app-bg-surface);
  border: 1px solid var(--el-border-color-light);
  border-radius: 7px;
  padding: 14px;
  min-width: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-content: start;
  gap: 10px;
}
.facts b {
  font-size: 17px;
}
.facts span,
small,
dt {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
.columns {
  grid-template-columns: minmax(475px, 43%) minmax(0, 1fr);
  align-items: start;
}
dl {
  display: grid;
  grid-template-columns: 78px 1fr;
  gap: 8px;
  margin: 2px 0 10px;
  font-size: 14px;
}
dd {
  margin: 0;
}
.bad {
  color: var(--el-color-danger);
}
.trace {
  container-type: inline-size;
}
@container (max-width:940px) {
  .facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
.reads {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 9px;
  margin-top: 16px;
  font-size: 13px;
  border-top: 1px solid var(--el-border-color-light);
  padding-top: 14px;
}
.reads span,
.reads small {
  color: var(--el-text-color-secondary);
}
.trace {
  display: grid;
  gap: 10px;
  grid-template-columns: minmax(0, 1fr);
  overflow-wrap: anywhere;
}
.trace-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

summary {
  cursor: pointer;
  color: var(--el-color-primary);
}
details p {
  font-size: 12px;
}
</style>
