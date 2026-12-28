<script setup lang="ts">
import { evaluationStamp as stamp } from '../domain/evaluationAnalysis'
import GroupTrend from '../components/workbench/GroupTrend.vue'
import EvaluationTrend from '../components/workbench/EvaluationTrend.vue'
import { modelTypes } from '../native-config/configMap'
import { computed, nextTick, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { Download, Refresh, Setting } from '@element-plus/icons-vue'
import { resource } from '../api/resource'
import { readAll } from '../api/pages'
import {
  verdicts,
  verdict,
  percentiles,
  type Summary,
  type Bucket,
  type EvaluationTask,
} from '../api/evaluations'
import { nativeDraft } from '../native-config/store'
import { evaluationOptions } from '../native-config/evaluationOptions'
import EvaluationTimeline from '../components/workbench/EvaluationTimeline.vue'
import {
  breakdown,
  deviceCards,
  fleetGroups,
  recentRange,
  duration,
  keyMetric,
  type Interval,
} from '../domain/evaluationAnalysis'
import EvaluationCoverage from '../components/workbench/EvaluationCoverage.vue'
import EvaluationTrace from '../components/workbench/EvaluationTrace.vue'
import EvaluationReplay from '../components/workbench/EvaluationReplay.vue'
import PolicyEditor from '../native-config/PolicyEditor.vue'
import { evaluationCsv } from '../utils/evaluationCsv'
const { farm } = defineProps<{ farm: string }>()
const emit = defineEmits<{ manageTasks: [] }>()
const root = ref<HTMLElement>()
const operations = ref(false)
const perPage = 12
const typeLabel = (k: string) =>
  (({ GROUP: '分组评价', FARM: '场级评价', unknown: '类型待核对' }) as Record<string, string>)[k] ??
  modelTypes[k] ??
  k
type View = {
  task?: string
  screen: 1 | 2 | 3 | 4
  title: string
  device: string
  group: string
  range?: Interval
  filter: string
  rule: string
  search: string
  unitPage: number
  page: number
  scroll: number
  metric: string
}
const initial = (): View => ({
  title: '全场',
  screen: 1,
  device: '',
  group: '',
  filter: '',
  rule: '',
  search: '',
  unitPage: 1,
  page: 1,
  scroll: 0,
  metric: '',
})
const path = ref<View[]>([initial()])
const state = computed(() => path.value[path.value.length - 1])
const depth = computed(() => state.value.screen)
function scrollToView() {
  void nextTick(() => root.value?.closest('.app-main')?.scrollTo({ top: state.value.scroll }))
}
function push(title: string, change: Partial<View>) {
  state.value.scroll = root.value?.closest('.app-main')?.scrollTop ?? 0
  path.value.push({ ...state.value, title, scroll: 0, page: 1, unitPage: 1, search: '', ...change })
  scrollToView()
}
function back(index: number) {
  path.value.splice(index + 1)
  scrollToView()
}
const common = { retry: false, gcTime: 0, refetchOnWindowFocus: false }
const tasks = useQuery({
  ...common,
  queryKey: ['evaluation-tasks', farm],
  queryFn: ({ signal }) =>
    resource<{ items: EvaluationTask[]; version: string }>(
      `evaluation-tasks?${new URLSearchParams({ farm_id: farm })}`,
      undefined,
      signal,
    ),
})
const config = useQuery({
  ...common,
  queryKey: computed(() => ['ee-groups', farm, nativeDraft.value?.hash]),
  enabled: computed(() => !!nativeDraft.value),
  queryFn: () => evaluationOptions(nativeDraft.value!, farm),
})
const level = ref('DEVICE'),
  id = ref('')
const rule = computed({
  get: () => state.value.rule,
  set: (v: string) => {
    state.value.rule = v || ''
    state.value.page = state.value.unitPage = 1
  },
})
const filter = computed({
  get: () => state.value.filter,
  set: (v: string) => {
    state.value.filter = v || ''
    state.value.page = state.value.unitPage = 1
  },
})
const range = ref<[Date, Date]>(recentRange(12))
const levels: Record<string, string> = { DEVICE: '设备评价', GROUP: '分组评价', FARM: '场级评价' }
const levelsInUse = computed(() => [...new Set(tasks.data.value?.items.map((t) => t.level) ?? [])])
watch(
  levelsInUse,
  (v) => {
    if (v.length && !v.includes(level.value)) level.value = v[0]
  },
  { immediate: true },
)
const all = computed(() =>
  [
    ...new Set(
      tasks.data.value?.items.filter((t) => t.level === level.value).flatMap((t) => t.targets) ??
        [],
    ),
  ].sort(),
)
const inventory = computed(() =>
  level.value === 'DEVICE'
    ? (config.data.value?.inventory ?? [])
    : all.value.map((id) => ({ id, name: id, type: level.value, group: '' })),
)
const groups = computed(() =>
  fleetGroups(
    inventory.value,
    all.value,
    events.value.filter((r) => inside(r) && (!rule.value || r.rule_id === rule.value)),
  ),
)
function groupLabel(key: string) {
  const asset = groups.value.find((t) => t.key === key)?.assets[0]
  if (!asset) return '未分组'
  if (!asset.group) return typeLabel(asset.type)
  return config.data.value?.groups.find((g) => g.id === asset.group)?.label ?? asset.group
}
const assets = computed(() =>
  state.value.group
    ? (groups.value.find((t) => t.key === state.value.group)?.assets ?? [])
    : groups.value.flatMap((t) => t.assets),
)
const ids = computed(() => {
  if (state.value.device) return all.value.includes(state.value.device) ? [state.value.device] : []
  if (!state.value.group) return all.value
  const active = new Set(all.value)
  return assets.value.map((d) => d.id).filter((id) => active.has(id))
})
const scope = computed(() => {
  const q = new URLSearchParams({
    farm_id: farm,
    target_scope: level.value,
    from: range.value[0].toISOString(),
    to: range.value[1].toISOString(),
  })
  for (const v of all.value) q.append('target_ids', v)
  return q.toString()
})
const enabled = computed(() => !!farm && !!all.value.length && range.value[0] < range.value[1])
const result = useQuery({
  ...common,
  queryKey: computed(() => ['evaluations', scope.value] as const),
  enabled,
  queryFn: ({ queryKey: [, q], signal }) => readAll<Summary>(`evaluations?${q}`, signal),
})
const stats = useQuery({
  ...common,
  queryKey: computed(() => ['statistics', scope.value] as const),
  enabled,
  queryFn: ({ queryKey: [, q], signal }) =>
    resource<{ buckets: Bucket[] }>(`statistics?${q}`, undefined, signal),
})
const events = computed(() =>
  [...(result.data.value ?? [])].sort(
    (a, b) => Date.parse(b.window.start) - Date.parse(a.window.start),
  ),
)
const interval = computed(
  () => state.value.range ?? { start: +range.value[0], end: +range.value[1] },
)
function inside(r: Summary) {
  const time = Date.parse(r.window.start)
  return time >= interval.value.start && time < interval.value.end
}
const included = computed(() => new Set(ids.value))
const fleet = computed(() =>
  events.value.filter(
    (r) =>
      included.value.has(r.target_id) &&
      (!state.value.task || state.value.task === r.task_id) &&
      inside(r) &&
      (!rule.value || r.rule_id === rule.value),
  ),
)
const rows = computed(() =>
  fleet.value.filter((r) => !filter.value || r.effective_verdict === filter.value),
)
const cards = computed(() => {
  const matching = new Set(rows.value.map((r) => r.target_id))
  return deviceCards(
    fleet.value,
    assets.value.map((d) => d.id),
  ).filter(
    (c) =>
      (!filter.value || matching.has(c.device)) &&
      c.device.toLowerCase().includes(state.value.search.trim().toLowerCase()),
  )
})
const shown = computed(() =>
  cards.value.slice((state.value.unitPage - 1) * perPage, state.value.unitPage * perPage),
)
const groupCards = computed(() => {
  const counts = new Map<string, number>()
  for (const r of rows.value) counts.set(r.target_id, (counts.get(r.target_id) ?? 0) + 1)
  return groups.value.map((t) => ({
    ...t,
    count: t.assets.length,
    enabled: t.registered.length,
    matching: t.assets.reduce((n, d) => n + (counts.get(d.id) ?? 0), 0),
  }))
})
const metrics = computed(() => {
  const t = breakdown(fleet.value)
  const ready = !!result.data.value
  return [
    ['全部事件', ready ? t.total : '—', '', ''],
    ['工程合格率', t.rate, '', 'primary'],
    ['不合格', ready ? t.fail : '—', 'FAIL', 'danger'],
    ['数据不足', ready ? t.incomplete : '—', 'INCOMPLETE', 'warning'],
    ['合格', ready ? t.pass : '—', 'PASS', 'success'],
    [
      '免考核',
      ready ? fleet.value.filter((r) => r.effective_verdict === 'EXEMPT').length : '—',
      'EXEMPT',
      'info',
    ],
  ] as const
})
const candidates = fleet
const size = 12
const visible = computed(() =>
  rows.value.slice((state.value.page - 1) * size, state.value.page * size),
)
const position = computed(() => candidates.value.findIndex((r) => r.key.result_id === id.value))
const current = computed(() => candidates.value[position.value])
const ruleStats = computed(() => {
  if (depth.value !== 1) return []
  const map = new Map<string, Summary[]>()
  for (const r of fleet.value) {
    const k = JSON.stringify([r.rule_id, r.basis_version, r.algorithm_hash])
    const list = map.get(k) ?? []
    list.push(r)
    map.set(k, list)
  }
  return Array.from(map.values(), (list) => ({
    rule: list[0].rule_id,
    version: list[0].basis_version,
    algorithm: list[0].algorithm_id ?? '—',
    hash: list[0].algorithm_hash,
    devices: new Set(list.map((x) => x.target_id)).size,
    samples: list.reduce((n, r) => n + Number(r.sample_count), 0).toLocaleString(),
    ...breakdown(list),
  }))
})
const rules = computed(() => [...new Set(events.value.map((r) => r.rule_id))])
function compare(group: string, next?: Interval) {
  push(groupLabel(group), { screen: 2, group, range: next ?? state.value.range })
}
function narrow(next: Interval) {
  state.value.range = next
  state.value.unitPage = state.value.page = 1
}
function clearWindow() {
  state.value.range = undefined
  state.value.unitPage = state.value.page = 1
}
function pickPeriod(next: Interval) {
  const matches = new Set(
    fleet.value
      .filter((e) => {
        const t = Date.parse(e.window.start)
        return t >= next.start && t < next.end
      })
      .map((e) => e.target_id),
  )
  const active = groups.value.filter((t) => t.assets.some((d) => matches.has(d.id)))
  if (active.length === 1) compare(active[0].key, next)
  else narrow(next)
}
function locate(next: Interval, device?: string) {
  if (device)
    push(device, {
      screen: 3,
      device,
      range:
        next.start === interval.value.start && next.end === interval.value.end
          ? state.value.range
          : next,
    })
  else narrow(next)
}
function openEvent(r: Summary) {
  id.value = r.key.result_id
  push('事件分析', { screen: 4 })
}
function reset() {
  path.value = [initial()]
}
watch(scope, reset)
function applyVerdict(key: string) {
  if (depth.value === 1) {
    const matched = new Set(
      fleet.value.filter((r) => !key || r.effective_verdict === key).map((r) => r.target_id),
    )
    const active = groups.value.filter((t) => t.assets.some((d) => matched.has(d.id)))
    if (active.length === 1) {
      compare(active[0].key)
      filter.value = key
      return
    }
  }
  filter.value = key === filter.value ? '' : key
}
function download() {
  const url = URL.createObjectURL(
    new Blob([evaluationCsv(rows.value)], { type: 'text/csv;charset=utf-8' }),
  )
  const a = document.createElement('a')
  a.href = url
  a.download = '评价结果-' + farm + '-' + Date.now() + '.csv'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
function refresh() {
  void tasks.refetch()
  if (enabled.value) {
    void stats.refetch()
    void result.refetch()
  }
}
const shortcuts = [
  { text: '近一年', months: 12 },
  { text: '近半年', months: 6 },
  { text: '近1月', months: 1 },
  { text: '近1周', months: 0 },
]
const demo = import.meta.env.MODE === 'mock' && import.meta.env.VITE_DEMO_WORKSPACE === '1'
const preset = ref<number | null>(12)
function choosePeriod(months: number) {
  preset.value = months
  range.value = recentRange(months)
  reset()
}
</script>
<template>
  <section class="workbench-stack ee" ref="root">
    <div class="line">
      <h1 class="app-section-title">运行评价</h1>
      <el-tag v-if="demo" type="warning" size="small">模拟数据 · 光储响应仅供演示</el-tag>
      <nav class="crumbs" aria-label="评价路径">
        <template v-for="(node, i) in path" :key="i">
          <span v-if="i" aria-hidden="true">&gt;</span>
          <button v-if="i < path.length - 1" type="button" @click="back(i)">
            {{ node.title }}
          </button>
          <strong v-else aria-current="page">{{ node.title }}</strong>
        </template>
      </nav>
      <div class="push"></div>
      <el-button v-if="depth < 4" :disabled="!ids.length" size="small" @click="operations = true"
        >历史结果管理</el-button
      >
      <PolicyEditor
        v-if="depth === 1"
        :farm="farm"
        initial="rule"
        trigger-label="评价规则"
      /><el-button v-if="depth === 1" :icon="Setting" size="small" @click="emit('manageTasks')"
        >评价任务管理</el-button
      >
    </div>
    <el-drawer
      v-model="operations"
      append-to-body
      destroy-on-close
      title="历史结果管理"
      size="min(1150px, 96vw)"
    >
      <EvaluationReplay
        v-if="operations"
        :farm="farm"
        :initial-range="[new Date(interval.start), new Date(interval.end)]"
        :initial-targets="ids"
        :level="level"
      />
    </el-drawer>
    <template v-if="depth === 4">
      <template v-if="current">
        <div class="line navigator">
          <el-button :disabled="!position" @click="id = candidates[position - 1].key.result_id"
            >上一事件</el-button
          >
          <el-select-v2
            v-model="id"
            filterable
            aria-label="选择评价事件"
            style="flex: 1; min-width: 210px"
            :options="
              candidates.map((r) => ({
                value: r.key.result_id,
                label: [
                  stamp(r.window.start),
                  r.target_id,
                  r.rule_id,
                  verdict(r.effective_verdict),
                ].join(' · '),
              }))
            "
          />
          <span>{{ position + 1 }} / {{ candidates.length }}</span>
          <el-button
            :disabled="position === candidates.length - 1"
            @click="id = candidates[position + 1].key.result_id"
            >下一事件</el-button
          >
        </div>
        <EvaluationTrace :key="current.key.result_id" :row="current" :farm="farm" />
      </template>
      <el-empty v-else description="当前筛选范围内无匹配事件" />
    </template>
    <template v-else>
      <div class="line filters">
        <el-radio-group
          v-if="depth === 1 && levelsInUse.length > 1"
          v-model="level"
          aria-label="评价对象范围"
        >
          <el-radio-button v-for="v in levelsInUse" :key="v" :value="v">{{
            levels[v] ?? v
          }}</el-radio-button>
        </el-radio-group>
        <strong v-if="depth === 1">{{ level === 'DEVICE' ? '全场概览' : levels[level] }}</strong>
        <strong v-else
          >{{ depth === 2 ? (level === 'DEVICE' ? '设备对比' : '对象对比') : '设备表现' }} ·
          {{ state.title }}</strong
        >
        <span v-if="depth > 1"
          >{{ stamp(new Date(interval.start).toISOString()) }} —
          {{ stamp(new Date(interval.end).toISOString()) }}</span
        >
        <el-button-group v-if="depth === 1" aria-label="快捷时段">
          <el-button
            v-for="s in shortcuts"
            :key="s.months"
            :type="preset === s.months ? 'primary' : 'default'"
            :aria-pressed="preset === s.months"
            @click="choosePeriod(s.months)"
            >{{ s.text }}</el-button
          >
        </el-button-group>
        <el-date-picker
          v-if="depth === 1"
          v-model="range"
          type="datetimerange"
          @change="preset = null"
          :clearable="false"
          start-placeholder="开始时间"
          end-placeholder="结束时间（不含）"
          style="max-width: 392px; min-width: 310px"
        />
        <el-button
          v-if="depth === 1"
          type="primary"
          :icon="Refresh"
          :loading="result.isFetching.value"
          @click="refresh"
          >查询</el-button
        >
      </div>
      <el-alert
        v-if="tasks.error.value || result.error.value || stats.error.value"
        :title="String(tasks.error.value || result.error.value || stats.error.value)"
        type="warning"
        :closable="false"
      />
      <el-alert
        v-if="config.error.value"
        title="无法读取工作库分组，请按评价对象查询。"
        type="info"
      />
      <el-empty
        v-if="!enabled && !tasks.isLoading.value"
        description="没有匹配的已发布评价对象，请核对任务与筛选范围。"
      />
      <template v-else>
        <div class="line drill">
          <strong v-if="depth !== 3">{{
            depth === 1
              ? '全场' + ' · ' + assets.length + ' 台设备'
              : depth === 2
                ? assets.length + ' 台设备'
                : state.device
          }}</strong>
          <span v-if="depth === 3"
            >有效样本合计
            {{ fleet.reduce((s, r) => s + Number(r.sample_count), 0).toLocaleString() }} ·
            按事件累加</span
          >
          <span v-if="depth < 3"
            >已配评价 {{ ids.length }} · 有结果
            {{ new Set(fleet.map((r) => r.target_id)).size }}</span
          >
          <span v-if="depth === 1 && state.range"
            >{{ stamp(new Date(interval.start).toISOString()) }} —
            {{ stamp(new Date(interval.end).toISOString()) }}</span
          >
          <el-button v-if="state.range" size="small" link type="primary" @click="clearWindow"
            >完整时段</el-button
          >
          <div class="push"></div>
          <el-select
            v-model="rule"
            clearable
            placeholder="全部规则"
            style="width: 124px"
            size="small"
            ><el-option v-for="v in rules" :key="v" :value="v"
          /></el-select>
          <el-select
            v-model="filter"
            clearable
            placeholder="全部判定"
            style="width: 104px"
            size="small"
            ><el-option v-for="(name, k) in verdicts" :key="k" :value="k" :label="name"
          /></el-select>
          <EvaluationCoverage
            :farm="farm"
            :level="level"
            :targets="ids"
            :start="interval.start"
            :end="interval.end"
            @select="
              (segment) => {
                push(segment.target_id + ' · ' + segment.task_id, {
                  screen: 3,
                  device: segment.target_id,
                  range: {
                    start: Date.parse(segment.window.start),
                    end: Date.parse(segment.window.end),
                  },
                  task: segment.task_id,
                  filter: '',
                  rule: '',
                  page: 1,
                })
                void result.refetch()
              }
            "
          />
          <el-button
            type="primary"
            size="small"
            :icon="Download"
            :disabled="!rows.length || result.isFetching.value || !!result.error.value"
            @click="download"
            >导出筛选结果 · {{ rows.length }} 条</el-button
          >
        </div>
        <div class="totals">
          <button
            v-for="[name, v, key, color] in metrics"
            :key="name"
            :class="{ chosen: filter === key && name !== '工程合格率' }"
            @click="applyVerdict(key)"
          >
            <span>{{ name }}</span
            ><b :style="{ color: color ? 'var(--el-color-' + color + ')' : undefined }">{{ v }}</b>
            <div v-if="name === '工程合格率'" class="meter">
              <i :style="{ width: typeof v === 'string' && v.endsWith('%') ? v : '0' }"></i>
            </div>
          </button>
        </div>
        <template v-if="depth === 1">
          <section class="mix">
            <EvaluationTrend :items="fleet" :range="interval" @compare="pickPeriod" />
            <div class="box breakdown">
              <strong>设备分组对比</strong
              ><small>选择分组对比组内设备 · 合格率按全部判定统计</small>
              <button v-for="c in groupCards" :key="c.key" @click="compare(c.key)">
                <div class="line">
                  <b>{{ groupLabel(c.key) }} · {{ c.count }} 台</b>
                  <div class="push"></div>
                  <strong>{{ c.rate }}</strong> ›
                </div>
                <div class="strip">
                  <i v-if="c.total" :style="{ width: (c.pass * 100) / c.total + '%' }"></i
                  ><i v-if="c.total" :style="{ width: (c.fail * 100) / c.total + '%' }"></i
                  ><i v-if="c.total" :style="{ width: (c.incomplete * 100) / c.total + '%' }"></i>
                </div>
                <small>{{
                  !c.enabled
                    ? '未配置评价任务'
                    : filter
                      ? c.matching + ' 个匹配事件'
                      : c.reporting +
                        ' 台有结果 · ' +
                        c.total +
                        ' 个事件 · 不合格 ' +
                        c.fail +
                        ' · 数据不足 ' +
                        c.incomplete
                }}</small>
              </button>
            </div>
          </section>
          <section v-if="ruleStats.length" class="box">
            <div class="line">
              <strong>规则统计</strong
              ><small>按规则、依据版本与算法摘要分别统计，样本按事件累加</small>
            </div>
            <el-table :data="ruleStats" size="small" max-height="250" show-overflow-tooltip>
              <el-table-column label="评价规则" prop="rule" min-width="140" />
              <el-table-column label="依据版本" prop="version" />
              <el-table-column label="算法" min-width="120"
                ><template #default="{ row }"
                  ><span :title="row.hash"
                    >{{ row.algorithm }} · {{ row.hash?.slice(0, 8) }}</span
                  ></template
                ></el-table-column
              >
              <el-table-column label="对象数" prop="devices" />
              <el-table-column label="事件数" prop="total" />
              <el-table-column label="有效样本" prop="samples" />
              <el-table-column label="不合格" prop="fail" />
              <el-table-column label="数据不足" prop="incomplete" />
              <el-table-column label="合格率" prop="rate" />
            </el-table>
          </section>
        </template>
        <template v-else-if="depth === 2">
          <section class="machines">
            <div class="line">
              <strong>设备表现</strong><small>按异常次数排序 · 合格率按所选时段及规则统计</small>
              <div class="push"></div>
              <el-input
                v-if="assets.length > perPage"
                v-model="state.search"
                @input="state.unitPage = 1"
                clearable
                size="small"
                placeholder="查找设备"
                style="width: 145px"
              />
              <el-pagination
                v-model:current-page="state.unitPage"
                size="small"
                :page-size="perPage"
                :total="cards.length"
                layout="prev,pager,next"
                :pager-count="5"
                hide-on-single-page
              />
            </div>
            <div class="units">
              <button v-for="c in shown" :key="c.device" @click="locate(interval, c.device)">
                <b :title="c.device">{{ c.device }}</b
                ><strong>{{ c.rate }}</strong>
                <span :class="{ bad: c.fail }"
                  >不合格 {{ c.fail }} · 数据不足 {{ c.incomplete }}</span
                >
                <span>{{ included.has(c.device) ? c.highlight : '未配置评价任务' }}</span>
              </button>
            </div>
            <el-empty v-if="!shown.length" :image-size="32" description="未找到设备" />
          </section>
          <GroupTrend
            v-if="shown.length && fleet.length"
            :items="fleet"
            :range="interval"
            :ids="shown.map((c) => c.device)"
            @select="locate(interval, $event)"
          />
          <EvaluationTimeline
            v-if="rows.length"
            :items="rows"
            :ids="shown.map((c) => c.device)"
            :range="interval"
            @locate="locate"
          />
        </template>
        <template v-else>
          <el-alert
            v-if="!all.includes(state.device)"
            type="info"
            title="此设备未配置评价任务，暂无可追溯事件。"
            :closable="false"
          />
          <EvaluationTrend
            v-model="state.metric"
            single
            :items="fleet"
            :range="interval"
            @analyze="openEvent"
          />
          <section class="box">
            <div class="line">
              <strong>事件明细 · {{ rows.length }}</strong
              ><small>点击查看评价依据与时序</small>
            </div>
            <el-table
              class="event-table"
              :data="visible"
              row-key="key.result_id"
              size="small"
              show-overflow-tooltip
              @row-click="openEvent"
            >
              <el-table-column label="事件开始时间" min-width="130"
                ><template #default="{ row }">{{
                  stamp(row.window.start)
                }}</template></el-table-column
              >
              <el-table-column prop="target_id" label="对象" min-width="83" />
              <el-table-column prop="rule_id" label="规则" min-width="125" />
              <el-table-column label="关键指标" min-width="158"
                ><template #default="{ row }">{{ keyMetric(row) }}</template></el-table-column
              >
              <el-table-column label="评价时长" width="110"
                ><template #default="{ row }">{{ duration(row) }}</template></el-table-column
              >
              <el-table-column prop="task_id" label="任务" min-width="120" />
              <el-table-column prop="sample_count" label="有效样本" width="82" />
              <el-table-column prop="source" label="来源" width="96" />
              <el-table-column label="判定" width="88"
                ><template #default="{ row }"
                  ><el-tag
                    size="small"
                    :type="
                      row.effective_verdict === 'PASS'
                        ? 'success'
                        : row.effective_verdict === 'FAIL'
                          ? 'danger'
                          : 'warning'
                    "
                    >{{ verdict(row.effective_verdict) }}</el-tag
                  ></template
                ></el-table-column
              >
              <el-table-column prop="reason" label="原因" min-width="155" />
            </el-table>
            <el-pagination
              v-model:current-page="state.page"
              size="small"
              layout="prev,pager,next"
              :pager-count="5"
              :page-size="size"
              :total="rows.length"
              hide-on-single-page
            />
            <small class="app-caption"
              >按事件起点统计，结束时刻不含在内。合格率分母仅含合格与不合格事件。</small
            >
          </section>
        </template>
        <details v-if="depth === 2 && stats.data.value?.buckets.length" class="box">
          <summary>原始查询统计 · 全场全部规则与判定</summary>
          <el-table :data="stats.data.value.buckets" max-height="270" size="small">
            <el-table-column
              prop="group_key"
              label="统计分组"
              min-width="270"
              show-overflow-tooltip
            />
            <el-table-column prop="numerator" label="合格" />
            <el-table-column prop="denominator" label="有效分母" />
            <el-table-column label="合格率"
              ><template #default="{ row }">{{
                Number(row.denominator) > 0
                  ? ((100 * row.numerator) / row.denominator).toFixed(1) + '%'
                  : '—'
              }}</template></el-table-column
            >
            <el-table-column prop="incomplete" label="数据不足" />
            <el-table-column prop="exempt" label="免考核" />
          </el-table>
        </details>
        <details v-if="depth === 3 && rows.length" class="box">
          <summary>性能分布 · 按对象、规则版本及指标统计</summary>
          <el-table :data="percentiles(rows)" max-height="270" size="small"
            ><el-table-column prop="name" label="对象与指标" min-width="265" /><el-table-column
              prop="count"
              label="有效值" /><el-table-column
              v-for="n in [50, 90, 95, 99]"
              :key="n"
              :prop="'p' + n"
              :label="'P' + n"
          /></el-table>
        </details>
      </template>
    </template>
  </section>
</template>
<style scoped>
.crumbs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  font-size: 16px;
}
.crumbs button {
  border: 0;
  background: none;
  cursor: pointer;
  font: inherit;
  color: var(--el-color-primary);
  padding: 5px 0;
}
.crumbs button:hover {
  text-decoration: underline;
}
.crumbs span {
  color: var(--el-text-color-secondary);
}
.mix {
  display: grid;
  grid-template-columns: minmax(0, 1.85fr) minmax(310px, 1fr);
  gap: 12px;
}
.breakdown {
  display: grid;
  gap: 9px;
  align-content: start;
  max-height: 440px;
  overflow: auto;
}
.breakdown button {
  font: inherit;
  color: inherit;
  text-align: left;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-light);
  border-radius: 6px;
  padding: 12px;
  cursor: pointer;
  font-size: 14px;
}
.breakdown button:hover {
  border-color: var(--el-color-primary);
}
.strip {
  display: flex;
  margin: 10px 0 7px;
  height: 5px;
  border-radius: 4px;
  background: var(--el-fill-color);
  overflow: hidden;
}
.strip i {
  background: var(--el-color-success);
}
.strip i:nth-child(2) {
  background: var(--el-color-danger);
}
.strip i:nth-child(3) {
  background: var(--el-color-warning);
}
@container (max-width:900px) {
  .mix {
    grid-template-columns: minmax(0, 1fr);
  }
}

.navigator {
  margin-bottom: 14px;
}
.machines small,
.box small {
  color: var(--el-text-color-secondary);
}
.machines .el-pagination {
  margin: 0;
}
.units {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 9px;
}
@container (min-width:1350px) {
  .units {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
}
@container (max-width:850px) {
  .units {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container (max-width:530px) {
  .units {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.units button b,
.units button span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.units button b {
  grid-column: 1;
  align-self: center;
}
.units button strong {
  grid-area: 1/2;
  justify-self: end;
}
.units button span {
  grid-column: 1/-1;
}
.units button {
  border: 1px solid var(--el-border-color-light);
  background: var(--app-bg-surface);
  border-radius: 6px;
  display: grid;
  gap: 3px;
  text-align: left;
  padding: 9px 13px;
  grid-template-columns: minmax(0, 1fr) auto;
  min-width: 0;
  color: var(--el-text-color-regular);
  cursor: pointer;
}
.units button:enabled:hover {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.units b {
  font-weight: 500;
  font-size: 13px;
}
.units strong {
  font-size: 19px;
  color: var(--el-text-color-primary);
}
.units span {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.units .bad {
  color: var(--el-color-danger);
}
.drill {
  font-size: 13px;
}
.ee {
  gap: 12px;
  container-type: inline-size;
}
.line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.push {
  flex: 1;
}
.totals {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}
.totals button,
.box,
.filters {
  border: 1px solid var(--el-border-color-light);
  border-radius: var(--el-border-radius-base);
  background: var(--app-bg-surface);
  padding: 13px;
  min-width: 0;
}
.totals button {
  position: relative;
  color: var(--el-text-color-secondary);
  text-align: left;
  cursor: pointer;
  font: inherit;
}
.totals b {
  display: block;
  color: var(--el-text-color-primary);
  font-size: 23px;
  line-height: 1.45;
  font-variant-numeric: tabular-nums;
}
.meter {
  position: absolute;
  bottom: 6px;
  left: 12px;
  right: 12px;
  background: var(--el-fill-color);
  height: 3px;
}
.meter i {
  display: block;
  height: 100%;
  background: var(--el-color-primary);
}
.totals button:hover,
.totals .chosen {
  border-color: var(--el-color-primary);
}
.box > .line {
  margin-bottom: 11px;
}
.ee :deep(.event-table .el-table__row),
summary {
  cursor: pointer;
}
.el-pagination {
  margin: 12px 0;
}
.filters :deep(.el-button),
.line :deep(.el-button) {
  margin: 0;
}
@container (max-width:900px) {
  .totals {
    grid-template-columns: repeat(3, 1fr);
  }
}
</style>
