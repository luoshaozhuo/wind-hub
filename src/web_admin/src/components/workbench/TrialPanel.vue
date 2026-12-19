<script lang="ts">
const pendingTrials = new Map<string, string>()
</script>
<script setup lang="ts">
import { computed, ref, onBeforeUnmount } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import {
  trialList,
  trialBudget,
  validatePlan,
  phaseNames,
  type Trial,
  type TrialPlan,
  type Round,
} from '../../api/trials'
import { resource } from '../../api/resource'
import { ApiError } from '../../api/client'
import { confirmChange } from '../../composables/useEditGuard'
import { feedback } from '../../composables/feedback'
import { formatTimestamp } from '../../utils/format'
import { useSession } from '../../stores/session'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{ farm: string; records: boolean }>()
const actor = useSession()
const farm = props.farm
const key = JSON.stringify([actor.current?.id, farm])
const selected = ref('')
const trialId = ref('')
const reason = ref('')
const busy = ref(false)
const pending = ref(pendingTrials.get(key))
let disposed = false
onBeforeUnmount(() => {
  disposed = true
})
const common = { refetchInterval: 1000, retry: false, gcTime: 0 }
const plans = useQuery({
  ...common,
  queryKey: ['trial-plans', farm],
  queryFn: ({ signal }) =>
    trialList<TrialPlan>('project/resources/serv_energy_trial', farm, signal),
  enabled: computed(() => !props.records),
})
const trials = useQuery({
  ...common,
  queryKey: ['trials', farm],
  queryFn: ({ signal }) => trialList<Trial>('trials', farm, signal),
})
const plan = computed(
  () =>
    plans.data.value?.find((p) => p.plan_id === selected.value) ??
    (!selected.value ? plans.data.value?.[0] : undefined),
)
const active = computed(() =>
  trials.data.value?.find((t) => !['ABORTED', 'COMPLETED'].includes(t.phase)),
)
const current = computed(() =>
  props.records ? trialId.value || trials.data.value?.[0]?.trial_id : active.value?.trial_id,
)
const detail = useQuery({
  ...common,
  queryKey: computed(() => ['trial-detail', farm, current.value] as const),
  enabled: computed(() => !!current.value),
  queryFn: ({ queryKey: [, farm_id, id], signal }) =>
    !id
      ? Promise.resolve(null)
      : resource<Trial>(
          `trials/${encodeURIComponent(id)}?${new URLSearchParams({ farm_id })}`,
          undefined,
          signal,
        ),
})
const rounds = useQuery({
  ...common,
  queryKey: computed(() => ['trial-rounds', farm, current.value] as const),
  enabled: computed(() => !!current.value && props.records),
  queryFn: ({ queryKey: [, site, id], signal }) =>
    !id
      ? Promise.resolve([] as Round[])
      : trialList<Round>(`trials/${encodeURIComponent(id)}/rounds`, site, signal),
})
const status = detail.data
const failure = computed(
  () =>
    trials.error.value ??
    (props.records ? rounds.error.value : plans.error.value) ??
    detail.error.value,
)
const blocked = computed(() =>
  !plan.value
    ? '请选择方案'
    : failure.value
      ? '读取失败，请重新核对'
      : !trials.isSuccess.value
        ? '正在核对运行状态'
        : active.value
          ? '已有试验正在执行'
          : validatePlan(plan.value),
)
const stamp = (at: string | null) => (at ? formatTimestamp(new Date(at)) : '—')
async function verify() {
  const op = pending.value
  if (!op) return
  const response = await resource<{
    operation_id: string
    state: string
    items: { trial_id: string }[]
  }>(`operations/${encodeURIComponent(op)}`)
  if (response.operation_id !== op) throw Error('操作编号不匹配。')
  if (['FAILED', 'REJECTED'].includes(response.state)) {
    pendingTrials.delete(key)
    pending.value = undefined
    throw Error('试验请求被拒绝。')
  }
  if (!response.items[0]?.trial_id) throw Error('请求待核实。')
  trialId.value = response.items[0].trial_id
  pendingTrials.delete(key)
  pending.value = undefined
  await trials.refetch()
}
async function run(action: 'start' | 'abort' | 'verify') {
  if (busy.value) return
  busy.value = true
  try {
    if (action === 'verify') {
      await verify()
      return
    }
    let path: 'trials' | `trials/${string}/abort` = 'trials'
    let body: unknown
    if (action === 'abort') {
      const t = status.value
      if (!t?.can_abort || !reason.value.trim() || t.trial_id !== current.value) return
      path = `trials/${encodeURIComponent(t.trial_id)}/abort`
      body = { farm_id: farm, reason: reason.value.trim() }
    } else {
      const p = plan.value
      if (!p || blocked.value || pending.value) return
      const payload = {
        farm_id: farm,
        plan_id: p.plan_id,
        config_hash: p.config_hash,
        confirmed_device_ids: p.device_ids,
        expires_at: new Date(Date.now() + 30000).toISOString(),
      }
      const c = await resource<{
        confirmation_id: string
        farm_id: string
        targets: string[]
        version: string
        expires_at: string
        count: number
      }>('confirmations', { action: 'trials', farm_id: farm, base_digest: p.config_hash, payload })
      if (disposed) return
      if (
        !c.confirmation_id ||
        c.farm_id !== farm ||
        c.version !== p.config_hash ||
        c.count !== p.device_ids.length ||
        JSON.stringify([...c.targets].sort()) !== JSON.stringify([...p.device_ids].sort())
      )
        throw Error('方案核对范围不一致。')
      if (
        !(await confirmChange(
          '启动试验 ' + p.plan_id,
          farm +
            ' · ' +
            c.targets.join('、') +
            '。阶跃 ' +
            p.cases.map((x) => x.step + ' ' + x.unit).join('、') +
            '，各 ' +
            p.repeats +
            ' 次，最长 ' +
            trialBudget(p) / 1000 +
            ' 秒。' +
            p.recovery_policy,
          '启动试验',
        ))
      )
        return
      if (
        disposed ||
        props.records ||
        blocked.value ||
        JSON.stringify(plan.value) !== JSON.stringify(p) ||
        !(Math.min(Date.parse(c.expires_at), Date.parse(payload.expires_at)) > Date.now())
      )
        throw Error('方案或控制条件已变化。')
      body = { ...payload, confirmation_id: c.confirmation_id }
    }
    const op = crypto.randomUUID()
    pending.value = op
    pendingTrials.set(key, op)
    try {
      await resource(path, body, undefined, 'POST', op)
    } catch (e) {
      if (e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 408) {
        pendingTrials.delete(key)
        pending.value = undefined
      }
      throw e
    }
    reason.value = ''
    await verify()
  } catch (e) {
    if (!disposed)
      feedback.warning(pending.value ? '结果待核实，请查询原操作。' : (e as Error).message)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="trial-layout">
    <WorkbenchPanel compact :title="records ? '试验记录' : '生效方案'">
      <el-table
        v-if="records"
        :data="trials.data.value ?? []"
        highlight-current-row
        row-key="trial_id"
        :current-row-key="current"
        height="320"
        @row-click="
          (t: Trial) => {
            trialId = t.trial_id
            reason = ''
          }
        "
      >
        <el-table-column prop="plan_id" label="方案" min-width="120" show-overflow-tooltip />
        <el-table-column label="进度" width="104"
          ><template #default="{ row }">{{
            phaseNames[row.phase] ?? row.phase
          }}</template></el-table-column
        >
        <el-table-column label="更新时间" width="185"
          ><template #default="{ row }">{{ stamp(row.changed_at) }}</template></el-table-column
        >
      </el-table>
      <el-table
        v-else
        :data="plans.data.value ?? []"
        highlight-current-row
        row-key="plan_id"
        :current-row-key="plan?.plan_id"
        height="260"
        @row-click="(p: TrialPlan) => (selected = p.plan_id)"
      >
        <el-table-column prop="plan_id" label="方案" min-width="128" show-overflow-tooltip />
        <el-table-column label="设备数" width="85"
          ><template #default="{ row }">{{ row.device_ids.length }}</template></el-table-column
        >
        <el-table-column label="轮次" width="76"
          ><template #default="{ row }">{{
            row.cases.length * row.repeats
          }}</template></el-table-column
        >
      </el-table>
    </WorkbenchPanel>
    <WorkbenchPanel compact :title="records ? '轮次与执行证据' : '准入与控制范围'">
      <p v-if="failure" role="status">{{ failure.message }}</p>
      <el-button v-if="pending" :loading="busy" @click="run('verify')">核对原操作</el-button>
      <template v-if="!records && plan">
        <p>{{ plan.plan_id }} · {{ plan.algorithm_id }} · {{ plan.device_ids.join('、') }}</p>
        <p class="app-caption">
          每轮等待上限 {{ plan.max_wait_ms / 1000 }} 秒，保持 {{ plan.hold_ms / 1000 }} 秒，恢复
          {{ plan.recovery_ms / 1000 }} 秒。累计 {{ trialBudget(plan) / 1000 }} /
          {{ plan.total_budget_ms / 1000 }} 秒。
        </p>
        <el-table :data="plan.cases" max-height="230">
          <el-table-column label="阶跃" width="104"
            ><template #default="{ row }">{{ row.step }} {{ row.unit }}</template></el-table-column
          >
          <el-table-column label="准入范围与观察窗口" min-width="200"
            ><template #default="{ row }"
              ><div v-for="r in row.entry_ranges" :key="r.signal">
                {{ r.signal }} {{ r.lower }} – {{ r.upper }} {{ r.unit }} ·
                {{ r.window_ms / 1000 }} 秒
              </div></template
            ></el-table-column
          >
        </el-table>
        <p class="app-caption">{{ blocked || plan.recovery_policy }}</p>
        <el-button
          type="primary"
          :disabled="!!blocked || !!pending"
          :loading="busy"
          @click="run('start')"
          >启动试验</el-button
        >
      </template>
      <template v-if="status && status.trial_id === current">
        <p>
          {{ status.plan_id }} · {{ phaseNames[status.phase] ?? status.phase }} · 第
          {{ status.round_index }} 轮 · 恢复状态 {{ status.recovery_state }}
        </p>
        <p class="app-caption">
          {{ status.trial_id }} · {{ stamp(status.changed_at) }} {{ status.reason }}
        </p>
        <div v-if="status.can_abort" class="abort">
          <el-input
            v-model="reason"
            placeholder="填写安全中止原因"
            maxlength="256"
            aria-label="安全中止原因"
          />
          <el-button type="danger" :loading="busy" :disabled="!reason.trim()" @click="run('abort')"
            >安全中止</el-button
          >
        </div>
        <el-table
          v-if="records"
          :data="rounds.data.value ?? []"
          height="285"
          empty-text="尚未进入首轮"
        >
          <el-table-column label="工况 / 重复" width="112"
            ><template #default="{ row }"
              >{{ row.case_no }} / {{ row.repeat_no }}</template
            ></el-table-column
          >
          <el-table-column label="设备" min-width="145" show-overflow-tooltip
            ><template #default="{ row }">{{
              row.device_ids.join('、')
            }}</template></el-table-column
          >
          <el-table-column label="开始 / 结束" width="186"
            ><template #default="{ row }"
              >{{ stamp(row.started_at) }}<br />{{ stamp(row.ended_at) }}</template
            ></el-table-column
          >
          <el-table-column label="周期引用" min-width="120" show-overflow-tooltip
            ><template #default="{ row }">{{
              row.cycle_ids.join('、') || '—'
            }}</template></el-table-column
          >
        </el-table>
      </template>
    </WorkbenchPanel>
  </div>
</template>
<style scoped>
.trial-layout {
  display: grid;
  grid-template-columns: minmax(300px, 2fr) minmax(0, 3fr);
  gap: 1rem;
  overflow-wrap: anywhere;
}
.abort {
  display: flex;
  gap: 0.5rem;
}
@media (max-width: 1050px) {
  .trial-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
