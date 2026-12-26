<script setup lang="ts">
import EvaluationBindings from './EvaluationBindings.vue'
import { useTaskRuntime } from '../composables/useTaskRuntime'
import { computed, ref, shallowRef, watch } from 'vue'
import {
  kinds,
  resourceKind,
  readPolicies,
  prepareApproval,
  type Kind,
  type Policy,
  type Catalog,
} from '../api/policies'
import { resource } from '../api/resource'
import { confirmAction, useEditGuard } from '../composables/useEditGuard'
import { feedback } from '../composables/feedback'
import { nativeDraft, commitPolicyBatch } from './store'
import { policyFields, examples } from './policyFields'
import { evaluationOptions } from './evaluationOptions'
const eeOptions = shallowRef<Awaited<ReturnType<typeof evaluationOptions>>>()
const scopeLabels: Record<string, string> = { farm: '风场', model: '型号', device: '设备' }
const props = defineProps<{
  farm: string
  initial?: Kind
  triggerLabel?: string
  taskMode?: boolean
}>()
const emit = defineEmits<{ dismiss: [] }>()
const open = ref(!!props.taskMode),
  loading = ref(false),
  busy = ref(false),
  failure = ref(''),
  refresh = ref(0)
const data = shallowRef<Catalog>(),
  kind = ref<Kind>(props.initial ?? 'parameter'),
  search = ref(''),
  selected = ref<Policy[]>([])
const runtime = useTaskRuntime(
  computed(() => 'task_evaluation' as const),
  computed(() => open.value && kind.value === 'evaluation'),
)
const editing = ref<Policy>(),
  original = ref<Policy>(),
  fields = ref<Record<string, string>>({})
const objectOptions = computed(() =>
  fields.value.target_scope === 'farm'
    ? [props.farm]
    : fields.value.target_scope === 'group'
      ? (eeOptions.value?.groups.map((g) => g.id) ?? [])
      : (eeOptions.value?.devices ?? []),
)
const targets = computed<string[]>({
  get: () => JSON.parse(fields.value.target_ids || '[]'),
  set: (v) => {
    fields.value.target_ids = JSON.stringify(v)
  },
})
function resetSelection() {
  selected.value = []
  search.value = ''
}
const lockedParameters = computed(
  () =>
    (original.value?.spec.parameters as { locked?: boolean }[] | undefined)?.some(
      (p) => p.locked,
    ) ?? false,
)
const domain = computed(() => resourceKind(kind.value) === 'serv_domain_policy')
const visible = computed(
  () =>
    data.value?.items.filter(
      (p) =>
        p.kind === kind.value &&
        [p.id, p.name, p.object_id]
          .join(' ')
          .toLowerCase()
          .includes(search.value.trim().toLowerCase()),
    ) ?? [],
)
const objects = computed(() =>
  editing.value?.scope === 'model'
    ? data.value?.models
    : editing.value?.scope === 'device'
      ? data.value?.devices.map((d) => d.id)
      : [props.farm],
)
const choices = computed<Record<string, string[]>>(() => {
  const list = data.value
  if (!list) return {} as Record<string, string[]>
  const ids = (k: Kind) => list.items.filter((x) => x.kind === k).map((x) => x.id)
  return {
    ...(kind.value === 'evaluation'
      ? {
          kafka_delivery_id: eeOptions.value?.deliveries ?? [],
          target_scope: ['device', 'group', 'farm'],
          period_zone: ['Asia/Shanghai', 'UTC'],
        }
      : {}),
    device_id: list.devices.map((d) => d.id),
    point: list.points,
    unit: list.units,
    x_unit: list.units,
    y_unit: list.units,
    operator: ['direct', 'sum', 'mean', 'difference', 'ratio', 'available_power'],
    interpolation: ['linear', 'step', 'loglog'],
    outside: ['reject', 'clamp'],
    access: ['read', 'write', 'subscribe', 'publish'],
    infrastructure_id: list.infrastructure,
    algorithm_id: ['tracking', 'continuous'],
    basis_id: ids('basis'),
    service_id: ids('evaluator'),
    rule_id: ids('rule'),
    resource_id: ids('resource'),
    output_role: ids('signal'),
    feedback_role: ids('signal'),
    recording_id: ids('recording'),
  }
})
const leave = useEditGuard('业务策略', () => !!editing.value)
async function close(done: () => void) {
  if (!busy.value && (await leave())) {
    editing.value = undefined
    done()
  }
}
watch(
  [open, () => nativeDraft.value?.hash, refresh],
  async ([show, hash], _, cleanup) => {
    const controller = new AbortController()
    cleanup(() => controller.abort())
    data.value = undefined
    selected.value = []
    failure.value = ''
    if (!show) return
    if (!hash) {
      failure.value = '请先在项目设定中加载工作库。'
      return
    }
    loading.value = true
    try {
      const file = nativeDraft.value
      const options =
        file?.version === '2.3.0' || file?.version === '2.4.0' || file?.version === '2.5.0'
          ? await evaluationOptions(file, props.farm)
          : undefined
      if (controller.signal.aborted) return
      eeOptions.value = options
      const result = await readPolicies(props.farm, hash, controller.signal)
      if (!controller.signal.aborted) data.value = result
    } catch (e) {
      if (!controller.signal.aborted) failure.value = String(e)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  },
  { immediate: true },
)
const baseline = ref('')
function edit(p?: Policy) {
  if (!data.value) return
  baseline.value = data.value.base_digest
  original.value = p
  editing.value = p
    ? JSON.parse(JSON.stringify(p))
    : {
        id: '',
        name: '',
        farm_id: props.farm,
        scope: 'farm',
        object_id: props.farm,
        revision: 1,
        enabled: false,
        from_ms: Date.now(),
        kind: kind.value,
        spec: {},
        inputs: [],
      }
  fields.value = {}
  for (const f of policyFields(kind.value)) {
    const value = p?.spec[f.key]
    fields.value[f.key] =
      value == null
        ? f.type === '!'
          ? 'false'
          : ''
        : f.type === '@'
          ? JSON.stringify(value, null, 2)
          : String(value)
  }
}
function clean(p: Policy) {
  const spec = { ...p.spec }
  for (const k of ['approved_digest', 'reviewer_id', 'reviewed_ms']) delete spec[k]
  return { ...p, spec }
}
function review(p: Policy) {
  return data.value?.evidence[p.id]
}
function label(p: Policy) {
  const e = review(p)
  return e
    ? [
        e.model,
        e.table,
        e.point,
        p.spec.role,
        e.direction === 'read' ? '读' : '写',
        e.unit,
        e.purpose,
      ].join(' · ')
    : '缺少直接点元数据'
}
async function perform(run: () => Promise<void>) {
  if (busy.value || !data.value) return
  busy.value = true
  try {
    await run()
    editing.value = undefined
    feedback.success('工作库已更新并回读，尚未发布。')
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') feedback.error(e instanceof Error ? e.message : String(e))
  } finally {
    busy.value = false
  }
}
function save(entries: Policy[], action: 'create' | 'update' | 'delete') {
  return perform(async () => {
    const current = data.value!
    if (editing.value && baseline.value !== current.base_digest)
      throw Error('版本已变化，请返回列表重新编辑。')
    const changes = entries
      .map((p) => {
        const old = current.items.find((row) => row.id === p.id && row.kind === p.kind)
        const values: Record<string, unknown> = { ...clean(p) }
        delete values.id
        if (action === 'update' && old) {
          const previous: Record<string, unknown> = { ...clean(old) }
          if (old.to_ms != null && p.to_ms == null) values.to_ms = null
          for (const k of Object.keys(values))
            if (JSON.stringify(previous[k]) === JSON.stringify(values[k])) delete values[k]
        }
        return {
          kind: resourceKind(p.kind),
          key: { id: p.id },
          action,
          ...(action === 'delete' ? {} : { values }),
        }
      })
      .filter((c) => !c.values || Object.keys(c.values).length)
    if (!changes.length) throw Error('没有需要提交的变更。')
    const lines = entries.map((p) => {
      const old = current.items.find((row) => row.kind === p.kind && row.id === p.id)
      if (action === 'delete') return '删除 ' + p.id + ' · ' + p.name
      const flat = (v: Policy) => ({
        ...v,
        ...Object.fromEntries(Object.entries(clean(v).spec).map(([k, x]) => ['参数.' + k, x])),
        spec: undefined,
      })
      const before: Record<string, unknown> = old ? flat(old) : {}
      const after: Record<string, unknown> = flat(p)
      return (
        p.id +
        ' · ' +
        [...new Set([...Object.keys(before), ...Object.keys(after)])]
          .filter((k) => JSON.stringify(before[k]) !== JSON.stringify(after[k]))
          .map(
            (k) =>
              k + ' ' + JSON.stringify(before[k] ?? '—') + ' → ' + JSON.stringify(after[k] ?? '—'),
          )
          .join('，')
      )
    })
    await confirmAction(lines.join('； '), '核对工作库变更', {
      confirmButtonText: '提交变更',
      type: 'warning',
    })
    await commitPolicyBatch(current.base_digest, async () => {
      const result = await resource<{ base_digest: string; affected: { key: { id: string } }[] }>(
        'project/changes',
        { base_digest: current.base_digest, farm_id: props.farm, changes },
      )
      if (
        !result.base_digest ||
        result.affected?.length !== changes.length ||
        changes.some((c, i) => result.affected[i]?.key.id !== c.key.id)
      )
        throw Error('变更回执不一致。')
      return result.base_digest
    })
  })
}
function submit() {
  const p = editing.value!
  if (!p.id.trim() || !p.object_id || (domain.value && !p.name.trim()))
    return feedback.warning('请填写标识、名称及适用对象。')
  if (
    p.kind === 'evaluation' &&
    (!fields.value.service_id ||
      !fields.value.rule_id ||
      !fields.value.kafka_delivery_id ||
      !fields.value.target_scope ||
      !targets.value.length)
  )
    return feedback.warning('请核对评价服务、规则、可靠分发及评价对象。')
  const algorithm =
    p.kind === 'rule'
      ? fields.value.algorithm_id
      : data.value?.items.find((r) => r.kind === 'rule' && r.id === fields.value.rule_id)?.spec
          .algorithm_id
  if (
    (p.kind === 'rule' || p.kind === 'evaluation') &&
    !choices.value.algorithm_id.includes(String(algorithm))
  )
    return feedback.warning('当前 EE 仅支持 tracking 和 continuous。示例算法不能用于生产任务。')
  const spec: Record<string, unknown> = {}
  for (const f of policyFields(p.kind)) {
    const text = fields.value[f.key]?.trim()
    if (!text) continue
    try {
      if (f.type === '#' && !Number.isFinite(Number(text))) throw Error()
      spec[f.key] =
        f.type === '@'
          ? JSON.parse(text)
          : f.type === '#'
            ? Number(text)
            : f.type === '!'
              ? text === 'true'
              : text
    } catch {
      return feedback.error('请核对' + f.label + '的格式。')
    }
  }
  if (p.kind === 'evaluation') {
    const rows = spec.signal_bindings
    if (
      !Array.isArray(rows) ||
      !rows.length ||
      rows.some(
        (r) =>
          !r.device_id ||
          !r.role ||
          !r.business_point_id ||
          !r.unit ||
          !(r.period_ms > 0 && r.max_gap_ms >= r.period_ms),
      )
    )
      return feedback.warning('请完善测点绑定，最大间隔不能小于采样周期。')
    if (new Set(rows.map((r) => JSON.stringify([r.device_id, r.role]))).size !== rows.length)
      return feedback.warning('同一设备的信号角色不能重复。')
  }
  return save([{ ...p, spec }], original.value ? 'update' : 'create')
}
const approvable = computed(
  () => selected.value.length > 0 && selected.value.every((p) => review(p)?.approved === false),
)
function approve() {
  return perform(async () => {
    const current = data.value!,
      rows = selected.value.slice()
    await commitPolicyBatch(current.base_digest, async () => {
      const commit = await prepareApproval(
        current,
        rows.map((p) => p.id),
      )
      await confirmAction(
        rows
          .map(
            (p) =>
              label(p) +
              ' · ' +
              (p.spec.approved_digest ?? '未审') +
              ' → ' +
              current.evidence[p.id]?.digest,
          )
          .join('； '),
        '核对测点用途与绑定摘要',
        { confirmButtonText: '确认审核' },
      )
      if (current !== data.value) throw Error('范围已变化。')
      return commit()
    })
  })
}
</script>
<template>
  <el-button v-if="!taskMode" plain size="small" @click="open = true">{{
    triggerLabel ?? '业务策略与审核'
  }}</el-button>
  <el-drawer
    v-model="open"
    append-to-body
    destroy-on-close
    size="min(1040px, 100vw)"
    :before-close="close"
    :title="taskMode ? '评价任务' : '业务策略与审核 · ' + farm"
    @closed="taskMode && emit('dismiss')"
  >
    <el-alert v-if="failure" type="error" :closable="false" :title="failure"
      ><el-button @click="refresh++">重新读取</el-button></el-alert
    >
    <el-skeleton v-else-if="loading" :rows="6" animated />
    <section v-else-if="data" class="policies" v-loading="busy">
      <template v-if="!editing">
        <div class="bar">
          <el-select v-if="!taskMode" v-model="kind" aria-label="策略类别" @change="resetSelection"
            ><el-option v-for="(name, k) in kinds" :key="k" :value="k" :label="name"
          /></el-select>
          <el-input v-model="search" placeholder="搜索标识、名称或对象" clearable />
          <el-button @click="edit()" type="primary">新增{{ kinds[kind] }}</el-button>
          <el-button v-if="kind === 'signal'" :disabled="!approvable" @click="approve"
            >审核所选</el-button
          >
          <el-button
            v-if="domain || kind === 'evaluation' || kind === 'evaluator'"
            :disabled="!selected.length"
            @click="
              save(
                selected.map((p) => ({ ...p, enabled: true })),
                'update',
              )
            "
            >启用</el-button
          >
          <el-button
            v-if="domain || kind === 'evaluation' || kind === 'evaluator'"
            :disabled="!selected.length"
            @click="
              save(
                selected.map((p) => ({ ...p, enabled: false })),
                'update',
              )
            "
            >停用</el-button
          >
        </div>
        <p v-if="taskMode" class="app-caption">
          在线评价使用可靠分发的 Kafka 业务数据。保存后需发布并加载配置，历史操作位于能量管理 →
          运行评价。
        </p>
        <p v-else class="app-caption">
          工作库 · 设备优先于型号，型号优先于风场。变更后需另行发布和通知。
        </p>
        <el-table
          :data="visible"
          :key="kind"
          height="100%"
          @selection-change="selected = $event"
          show-overflow-tooltip
          tooltip-effect="light"
        >
          <el-table-column type="selection" width="44" />
          <el-table-column prop="id" label="标识" sortable min-width="132" />
          <el-table-column prop="name" label="名称" sortable min-width="132" />
          <template v-if="taskMode">
            <el-table-column prop="spec.service_id" label="评价服务" min-width="120" />
            <el-table-column prop="spec.rule_id" label="评价规则" min-width="130" />
            <el-table-column prop="spec.kafka_delivery_id" label="可靠分发任务" min-width="145" />
            <el-table-column label="评价对象" min-width="135">
              <template #default="{ row }">{{ row.spec.target_ids?.join('、') || '—' }}</template>
            </el-table-column>
          </template>
          <el-table-column v-else label="适用范围" min-width="145"
            ><template #default="{ row }"
              >{{ scopeLabels[row.scope] }} · {{ row.object_id }}</template
            ></el-table-column
          >
          <el-table-column
            v-if="kind === 'signal'"
            label="型号 · 点表 · 业务点 · 角色 · 方向 · 单位 · 用途"
            min-width="355"
            ><template #default="{ row }">{{
              row.spec.point ? label(row) : row.inputs.join('、')
            }}</template></el-table-column
          >
          <el-table-column v-if="kind === 'signal'" label="审核" width="120"
            ><template #default="{ row }">{{
              !row.spec.point
                ? '派生'
                : review(row)?.approved
                  ? '已审核'
                  : row.spec.approved_digest
                    ? '需重新审核'
                    : '待审核'
            }}</template></el-table-column
          >
          <el-table-column v-if="domain" prop="revision" sortable label="版本" width="102" />
          <el-table-column v-if="domain || kind === 'basis'" label="生效区间" min-width="240"
            ><template #default="{ row }"
              >{{ new Date(row.from_ms).toLocaleString() }} 至
              {{ row.to_ms == null ? '长期' : new Date(row.to_ms).toLocaleString() }}</template
            ></el-table-column
          >
          <el-table-column
            v-if="domain || kind === 'evaluation' || kind === 'evaluator'"
            label="状态"
            width="82"
            ><template #default="{ row }">{{
              row.enabled ? '启用' : '停用'
            }}</template></el-table-column
          >
          <el-table-column v-if="kind === 'evaluation'" label="运行评价" min-width="180">
            <template #default="{ row }">
              {{ runtime.status(row.id) }}
              <el-button
                link
                type="primary"
                :disabled="busy || !runtime.allowed(row.id)"
                @click="runtime.toggle(row.id)"
              >
                {{
                  runtime.status(row.id) === '待核对'
                    ? '核对'
                    : runtime.states.value.get(row.id)?.actions.includes('stop')
                      ? '停止'
                      : '启动'
                }}
              </el-button>
            </template>
          </el-table-column>
          <el-table-column fixed="right" label="操作" width="132"
            ><template #default="{ row }"
              ><el-button link type="primary" @click="edit(row)">编辑</el-button
              ><el-button link type="danger" @click="save([row], 'delete')"
                >删除</el-button
              ></template
            ></el-table-column
          >
        </el-table>
      </template>
      <template v-else>
        <el-form label-position="top" class="fields">
          <el-alert
            v-if="
              kind === 'evaluation' &&
              (!choices.service_id.length ||
                !choices.rule_id.length ||
                !choices.kafka_delivery_id.length)
            "
            class="wide"
            type="warning"
            :closable="false"
            :title="
              '当前风场缺少' +
              [
                !choices.service_id.length ? '评价服务' : '',
                !choices.rule_id.length ? '评价规则' : '',
                !choices.kafka_delivery_id.length ? '可靠 Kafka 业务分发' : '',
              ]
                .filter(Boolean)
                .join('、') +
              '，请先配置。'
            "
          />
          <el-form-item label="标识"
            ><el-input v-model.trim="editing.id" :disabled="!!original"
          /></el-form-item>
          <template v-if="domain">
            <el-form-item label="名称"><el-input v-model.trim="editing.name" /></el-form-item>
            <el-form-item label="层级"
              ><el-select v-model="editing.scope" @change="editing.object_id = objects?.[0] ?? ''"
                ><el-option label="风场" value="farm" /><el-option
                  label="型号"
                  value="model" /><el-option label="设备" value="device" /></el-select
            ></el-form-item>
            <el-form-item label="适用对象"
              ><el-select v-model="editing.object_id" filterable
                ><el-option v-for="id in objects" :key="id" :value="id" /></el-select
            ></el-form-item>
            <el-form-item label="版本"
              ><el-input-number v-model="editing.revision" :min="1" :precision="0"
            /></el-form-item>
            <el-form-item label="输入角色（按顺序）"
              ><el-select v-model="editing.inputs" multiple filterable
                ><el-option
                  v-for="p in data.items.filter((q) => q.kind === 'signal' && q.id !== editing?.id)"
                  :key="p.id"
                  :value="p.id" /></el-select
            ></el-form-item>
          </template>
          <template v-if="domain || kind === 'basis'">
            <el-form-item label="生效时间"
              ><el-date-picker
                v-model="editing.from_ms"
                type="datetime"
                value-format="x"
                :clearable="false"
                @change="editing.from_ms = Number($event)"
            /></el-form-item>
            <el-form-item label="失效时间（可留空）"
              ><el-date-picker
                v-model="editing.to_ms"
                type="datetime"
                value-format="x"
                @change="editing.to_ms = $event ? Number($event) : undefined"
            /></el-form-item>
          </template>
          <el-form-item
            v-for="f in policyFields(kind)"
            :key="f.key"
            :label="f.label"
            :class="{ wide: f.type === '@' }"
          >
            <EvaluationBindings
              v-if="kind === 'evaluation' && f.key === 'signal_bindings'"
              v-model="fields[f.key]"
              :devices="choices.device_id"
              :points="data.points"
              :units="data.units"
            />
            <el-select
              v-else-if="kind === 'evaluation' && f.key === 'target_ids'"
              v-model="targets"
              multiple
              collapse-tags
              collapse-tags-tooltip
              filterable
            >
              <el-option v-for="v in objectOptions" :key="v" :value="v" />
            </el-select>
            <el-select
              v-else-if="choices[f.key]"
              v-model="fields[f.key]"
              filterable
              clearable
              :allow-create="f.key === 'period_zone'"
              @change="f.key === 'target_scope' && (targets = [])"
              ><el-option
                v-for="v in choices[f.key]"
                :key="v"
                :value="v"
                :label="
                  f.key === 'target_scope'
                    ? (
                        { device: '单机', group: '设备组整体', farm: '全场' } as Record<
                          string,
                          string
                        >
                      )[v]
                    : v
                "
            /></el-select>
            <el-switch
              v-else-if="f.type === '!'"
              v-model="fields[f.key]"
              active-value="true"
              inactive-value="false"
            />
            <el-input
              v-else-if="f.type === '@'"
              v-model="fields[f.key]"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 8 }"
              :readonly="f.key === 'parameters' && lockedParameters"
              :placeholder="
                examples[f.key] ??
                (f.key.endsWith('conditions') || f.key === 'exemptions'
                  ? examples.thresholds
                  : 'JSON 数组')
              "
            />
            <el-input v-else v-model="fields[f.key]" :type="f.type === '#' ? 'number' : 'text'" />
          </el-form-item>
        </el-form>
        <div class="bar">
          <el-button
            @click="
              leave().then((ok) => {
                if (ok) editing = undefined
              })
            "
            >返回列表</el-button
          ><el-button type="primary" @click="submit">预览变更</el-button>
        </div>
      </template>
    </section>
  </el-drawer>
</template>
<style scoped>
.policies {
  height: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--app-space-3);
  min-height: 0;
}
.bar {
  display: flex;
  gap: var(--app-space-2);
  align-items: center;
  flex-wrap: wrap;
}
.bar .el-select {
  width: 160px;
}
.bar .el-input {
  width: 220px;
}
.bar .el-button {
  margin: 0;
}
.fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(250px, 100%), 1fr));
  column-gap: var(--app-space-4);
  overflow: auto;
  min-height: 0;
  padding-inline: 2px;
}
.wide {
  grid-column: 1/-1;
}
</style>
