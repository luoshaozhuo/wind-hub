<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowDown, ArrowUp, Delete, Plus, Rank } from '@element-plus/icons-vue'
import ParameterField from './ParameterField.vue'
import ParameterPreview from './ParameterPreview.vue'
import {
  contextFrom,
  contextKey,
  contextLabel,
  copy,
  demoFleet,
  groupError,
  isAllocation,
  isDeviceScoped,
  isEditable,
  materialize,
  modeNames,
  modeOptions,
  parameterFields,
  stepDescriptions,
  type Binding,
  type Context,
  type Direction,
  type Group,
  type Groups,
  type Knot,
  type PanelId,
  type Scalar,
} from '../../domain/energyParameterFlow'
import type { Mode } from '../../domain/energyOptions'

const props = defineProps<{ id: PanelId; groups: Groups }>()
const emit = defineEmits<{ stage: [groups: Groups]; cancel: [] }>()
const selectedMode = ref<Mode>(modeOptions(props.id)[0] ?? 'AGC')
const scope = ref<'service' | 'mode' | 'device'>('service')
const direction = ref<Direction | 'common'>('up')
const device = ref<string>(demoFleet[0])
const editing = ref<Groups>({})
const selectedRows = ref<string[]>([])
const focusedError = ref('')
const dragFrom = ref(-1)
const context = computed<Context>(() => ({
  id: props.id,
  mode:
    modeOptions(props.id).length && (props.id !== 'global' || scope.value === 'mode')
      ? selectedMode.value
      : undefined,
  direction: isAllocation(props.id) && direction.value !== 'common' ? direction.value : undefined,
  device:
    isDeviceScoped(props.id) || (props.id === 'global' && scope.value === 'device')
      ? device.value
      : undefined,
}))
const modeChoices = computed(() => modeOptions(props.id).map((m) => ({ label: m, value: m })))
const key = computed(() => contextKey(context.value))
const resolve = (c: Context) =>
  editing.value[contextKey(c)] ?? props.groups[contextKey(c)] ?? materialize(c)
const current = computed(() => resolve(context.value))
const specs = computed(() => parameterFields(context.value, current.value.values))
const algorithm = computed(() => specs.value.filter((s) => s.algorithm))
const parameters = computed(() => specs.value.filter((s) => !s.algorithm))
const editable = computed(() => isEditable(props.id))
const tableVisible = computed(
  () => isDeviceScoped(props.id) || (props.id === 'global' && scope.value === 'device'),
)
const tableFields = computed(() =>
  specs.value.filter(
    (f) =>
      (props.id === 'state' && ['pPolicy', 'qPolicy', 'sample'].includes(f.key)) ||
      (props.id === 'available' && f.key === 'powerModel') ||
      (props.id === 'capability' && ['capability', 'pMax', 'qMax'].includes(f.key)) ||
      (props.id === 'commands' && ['point', 'semantic'].includes(f.key)) ||
      props.id === 'global',
  ),
)
const tableRows = computed(() =>
  demoFleet.map((id) => ({ id, group: resolve({ ...context.value, device: id }) })),
)
const tableSpecs = computed(() => tableFields.value.map((f) => ({ ...f, algorithm: false })))
const errors = computed(() =>
  Object.entries(editing.value).flatMap(([k, g]) => {
    const c = contextFrom(k)
    const message = groupError(c, g)
    return message ? [contextLabel(c) + '：' + message] : []
  }),
)
function setValue(k: string, value: Scalar, c: Context = context.value) {
  const g = resolve(c)
  const values = { ...g.values, [k]: value }
  editing.value[contextKey(c)] = materialize(c, { ...g, values })
  focusedError.value = ''
}
function put(extra: Partial<Group>) {
  editing.value[key.value] = { ...current.value, ...extra }
  focusedError.value = ''
}
function pickRows(rows: { id: string }[]) {
  selectedRows.value = rows.map((r) => r.id)
}
function batchCopy() {
  if (!selectedRows.value.length) return
  const source = copy(current.value)
  for (const id of selectedRows.value) {
    if (id === device.value) continue
    const c = { ...context.value, device: id }
    const original = resolve(c)
    const values = { ...source.values }
    if (props.id === 'commands') values.point = original.values.point!
    editing.value[contextKey(c)] = materialize(c, { ...source, values })
  }
}
function curveCell(index: number, field: keyof Knot, value: number | undefined) {
  put({
    curve: current.value.curve?.map((p, i) => (i === index ? { ...p, [field]: value ?? NaN } : p)),
  })
}
function moveKnot(index: number, point: Knot) {
  put({ curve: current.value.curve?.map((p, i) => (i === index ? point : p)) })
}
function addKnot() {
  const points = current.value.curve ?? []
  const last = points[points.length - 1]
  put({ curve: [...points, { wind: (last?.wind ?? -1) + 1, power: last?.power ?? 0 }] })
}
function updateBinding(index: number, k: keyof Binding, value: string | number) {
  put({ bindings: current.value.bindings?.map((b, i) => (i === index ? { ...b, [k]: value } : b)) })
}
let bindingSequence = 0
function addBinding() {
  put({
    bindings: [
      ...(current.value.bindings ?? []),
      {
        id: 'point-' + Date.now() + '-' + ++bindingSequence,
        scope: '设备',
        signal: '',
        point: '',
        redis: '',
        unit: 'kW',
        ttl: 3,
      },
    ],
  })
}
function startDrag(event: DragEvent, index: number, deviceId: string) {
  dragFrom.value = index
  event.dataTransfer?.setData('text/plain', deviceId)
}
function finishDrag(index: number) {
  reorder(dragFrom.value, index)
  dragFrom.value = -1
}
function reorder(from: number, to: number) {
  const order = [...(current.value.order ?? [])]
  if (from < 0 || to < 0 || from >= order.length || to >= order.length || from === to) return
  const [moved] = order.splice(from, 1)
  order.splice(to, 0, moved!)
  put({ order })
}
function save() {
  if (errors.value.length) {
    focusedError.value = errors.value[0]!
    return
  }
  emit('stage', copy(editing.value))
}
const fixedRules: Partial<Record<PanelId, string[]>> = {
  'p-arb': [
    'INR 惯量响应 ＞ PFR 一次调频 ＞ AGC 自动发电控制。',
    '仅在模式使能且候选目标有效时进入选择；固定优先级不可改写。',
  ],
  'q-arb': ['PVR 一次调压 ＞ AVC 自动电压控制。', '有功和无功通道分别仲裁，互不替代。'],
  joint: [
    '用设备共同 P/Q 能力约束检查分配候选。',
    '检查配置一致性与候选有效性；无可行候选时不生成有效指令。',
  ],
  safety: [
    '依次检查控制权限、设备状态、配置约束、指令有效性。',
    '未通过的候选不进入指令生成。本页不会修改授权或执行校验。',
  ],
}
const statusRows = [
  ['待执行', '请求已受理，尚无终态。'],
  ['执行成功', '收到明确的执行成功结果。'],
  ['执行失败', '收到明确失败结果，应保留原因。'],
  ['通信超时', '查询未及时完成，执行状态未确认。'],
]
defineExpose({
  dirty: computed(() => Object.keys(editing.value).length > 0),
  save,
  canSave: computed(() => Object.keys(editing.value).length > 0 && !errors.value.length),
})
</script>

<template>
  <section class="editor-intro" aria-label="步骤说明">
    <h3 class="app-panel-title">步骤说明</h3>
    <p class="app-body">{{ stepDescriptions[id] }}</p>
    <ul v-if="fixedRules[id]">
      <li v-for="rule in fixedRules[id]" :key="rule">{{ rule }}</li>
    </ul>
  </section>
  <section class="editor-stack" aria-label="配置参数">
    <div class="editor-config-head">
      <h3 class="app-panel-title">配置参数</h3>
      <el-tag v-if="!editable" size="small" type="info" effect="plain">固定规则 · 只读</el-tag>
    </div>
    <p v-if="!editable" class="app-caption">本步骤无可配置参数。</p>
    <template v-else>
      <template v-if="id === 'global'">
        <el-segmented
          v-model="scope"
          :options="[
            { value: 'service', label: '服务与时序' },
            { value: 'mode', label: '模式使能' },
            { value: 'device', label: '设备通道' },
          ]"
          aria-label="全局参数分类"
        />
      </template>
      <div v-if="modeChoices.length && context.mode" class="editor-mode">
        <el-segmented v-model="selectedMode" :options="modeChoices" aria-label="控制模式" />
        <span class="app-caption">{{ modeNames[selectedMode] }}</span>
      </div>
      <div v-if="isAllocation(id)" class="editor-mode">
        <el-segmented
          v-model="direction"
          :options="[
            { label: '上调', value: 'up' },
            { label: '下调', value: 'down' },
            { label: '公共参数', value: 'common' },
          ]"
          aria-label="分配方向"
        />
        <span class="app-caption">按模式分别配置上、下调；公共参数两方向共用。</span>
      </div>
      <template v-if="tableVisible">
        <section class="editor-device" aria-label="设备批量配置">
          <div class="editor-section-head">
            <h3 class="app-panel-title">设备批量配置</h3>
            <el-button :disabled="!selectedRows.some((row) => row !== device)" @click="batchCopy"
              >将 {{ device }} 配置复制给所选设备</el-button
            >
          </div>
          <el-table :data="tableRows" row-key="id" size="small" @selection-change="pickRows">
            <el-table-column type="selection" reserve-selection width="38" />
            <el-table-column label="设备" width="96">
              <template #default="{ row }"
                ><el-button
                  link
                  :type="row.id === device ? 'primary' : 'info'"
                  @click="device = row.id"
                  >{{ row.id }}</el-button
                ></template
              >
            </el-table-column>
            <el-table-column
              v-for="spec in tableSpecs"
              :key="spec.key"
              :label="spec.label + (spec.unit ? ' (' + spec.unit + ')' : '')"
              :min-width="spec.options ? 130 : 100"
            >
              <template #default="{ row }">
                <ParameterField
                  compact
                  :spec="spec"
                  :value="row.group.values[spec.key]"
                  @update="setValue(spec.key, $event, { ...context, device: row.id })"
                />
              </template>
            </el-table-column>
          </el-table>
          <div class="editor-section-head editor-scope-label">
            <strong>{{ device }} · 详细参数</strong>
            <span v-if="id === 'commands'" class="app-caption"
              >复制保留各设备原有的 Commander 测点映射。</span
            >
          </div>
        </section>
      </template>
      <div v-if="algorithm.length" class="algorithm-fields">
        <ParameterField
          v-for="f in algorithm"
          :key="f.key"
          :spec="f"
          :value="current.values[f.key]"
          @update="setValue(f.key, $event)"
        />
      </div>
      <el-form v-if="parameters.length" class="editor-grid" @submit.prevent>
        <ParameterField
          v-for="f in parameters"
          :key="f.key"
          :spec="f"
          :value="current.values[f.key]"
          @update="setValue(f.key, $event)"
        />
      </el-form>
      <section v-if="current.bindings" aria-label="测点绑定表">
        <div class="editor-section-head">
          <h3 class="app-panel-title">全场与设备测点</h3>
          <el-button :icon="Plus" @click="addBinding">添加测点</el-button>
        </div>
        <el-table :data="current.bindings" row-key="id" size="small">
          <el-table-column label="范围" width="77">
            <template #default="{ row, $index }"
              ><el-select
                :model-value="row.scope"
                aria-label="测点范围"
                @update:model-value="updateBinding($index, 'scope', $event)"
              >
                <el-option label="全场" value="全场" /><el-option
                  label="设备"
                  value="设备"
                /> </el-select
            ></template>
          </el-table-column>
          <el-table-column
            v-for="[field, label, width] in [
              ['signal', '测点', 92],
              ['point', '业务点映射', 138],
              ['redis', 'Redis Key', 135],
              ['unit', '单位', 62],
            ] as const"
            :key="field"
            :label="label"
            :min-width="width"
          >
            <template #default="{ row, $index }"
              ><el-input
                :model-value="row[field]"
                :aria-label="label"
                @update:model-value="updateBinding($index, field, $event)"
            /></template>
          </el-table-column>
          <el-table-column label="有效期 (s)" width="83"
            ><template #default="{ row, $index }"
              ><el-input-number
                :model-value="row.ttl"
                :controls="false"
                aria-label="有效期（s）"
                @update:model-value="updateBinding($index, 'ttl', $event ?? NaN)" /></template
          ></el-table-column>
          <el-table-column label="" width="50" fixed="right"
            ><template #default="{ $index }"
              ><el-button
                text
                :icon="Delete"
                aria-label="移除测点"
                @click="
                  put({ bindings: current.bindings?.filter((_, i) => i !== $index) })
                " /></template
          ></el-table-column>
        </el-table>
      </section>
      <section v-if="current.curve" aria-label="风机功率曲线编辑">
        <div class="editor-section-head">
          <h3 class="app-panel-title">风机功率曲线</h3>
          <el-button :icon="Plus" @click="addKnot">添加曲线点</el-button>
        </div>
        <ParameterPreview kind="wind" :group="current" @move="moveKnot" />
        <el-table :data="current.curve" size="small">
          <el-table-column label="风速 (m/s)"
            ><template #default="{ row, $index }"
              ><el-input-number
                :model-value="row.wind"
                :controls="false"
                :aria-label="'风速点 ' + ($index + 1)"
                @update:model-value="curveCell($index, 'wind', $event)" /></template
          ></el-table-column>
          <el-table-column label="功率 (kW)"
            ><template #default="{ row, $index }"
              ><el-input-number
                :model-value="row.power"
                :controls="false"
                :aria-label="'功率点 ' + ($index + 1)"
                @update:model-value="curveCell($index, 'power', $event)" /></template
          ></el-table-column>
          <el-table-column width="54" fixed="right"
            ><template #default="{ $index }"
              ><el-button
                text
                :icon="Delete"
                aria-label="移除曲线点"
                @click="put({ curve: current.curve?.filter((_, i) => i !== $index) })" /></template
          ></el-table-column>
        </el-table>
        <p class="app-caption">
          按风速从小到大输入，0～80 m/s；功率单位为 kW。可在表内输入，也可拖动曲线点。
        </p>
      </section>
      <section v-if="id === 'capability'">
        <div class="editor-section-head">
          <h3 class="app-panel-title">P/Q 能力曲线</h3>
          <span class="app-caption">按当前容量、上下限和预留实时预览</span>
        </div>
        <ParameterPreview kind="capability" :group="current" />
      </section>
      <section v-if="current.order" aria-label="设备优先级排序">
        <div class="editor-section-head">
          <h3 class="app-panel-title">设备优先级</h3>
          <span class="app-caption">拖拽排序，也可使用上下按钮</span>
        </div>
        <ol class="ranking">
          <li
            v-for="(item, index) in current.order"
            :key="item"
            draggable="true"
            @dragstart="startDrag($event, index, item)"
            @dragover.prevent
            @drop.prevent="finishDrag(index)"
            @dragend="dragFrom = -1"
          >
            <el-icon><Rank /></el-icon><span>{{ index + 1 }}. {{ item }}</span>
            <div>
              <el-button
                text
                :icon="ArrowUp"
                :disabled="index === 0"
                :aria-label="'上移 ' + item"
                @click="reorder(index, index - 1)"
              /><el-button
                text
                :icon="ArrowDown"
                :disabled="index === current.order.length - 1"
                :aria-label="'下移 ' + item"
                @click="reorder(index, index + 1)"
              />
            </div>
          </li>
        </ol>
      </section>
      <section v-if="id === 'tracking'">
        <h3 class="app-panel-title">执行状态说明</h3>
        <dl class="status-explainer">
          <template v-for="[k, v] in statusRows" :key="k"
            ><dt>{{ k }}</dt>
            <dd>{{ v }}</dd></template
          >
        </dl>
      </section>
      <p v-if="focusedError || errors.length" class="editor-error" role="alert">
        {{ focusedError || errors[0] }}
      </p>
    </template>
  </section>
</template>

<style scoped>
.editor-intro {
  margin-block-end: var(--app-space-4);
  padding: var(--app-space-3);
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.editor-intro p,
.editor-intro ul {
  margin-block: var(--app-space-2) 0;
}
.editor-intro li + li {
  margin-block-start: var(--app-space-1);
}
.editor-config-head {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.editor-config-head + p {
  margin-block: 0;
}
.editor-stack {
  display: grid;
  gap: var(--app-space-4);
}
.editor-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-3) var(--app-space-4);
}
.editor-mode,
.editor-section-head {
  display: flex;
  gap: var(--app-space-2);
  align-items: center;
  flex-wrap: wrap;
}
.editor-section-head {
  justify-content: space-between;
  margin-block-end: var(--app-space-2);
}
.editor-scope-label {
  margin-block-start: var(--app-space-3);
  margin-block-end: 0;
}
.algorithm-fields {
  display: grid;
  gap: var(--app-space-2);
  max-width: 480px;
}
.editor-device,
.algorithm-fields {
  padding-block-end: var(--app-space-3);
  border-block-end: var(--app-line-thin) var(--app-border-soft);
}
.editor-stack :deep(.el-table .el-input-number) {
  width: 100%;
}
.editor-error {
  color: var(--el-color-danger);
  margin: 0;
}
.ranking {
  padding: 0;
  margin: 0;
  list-style: none;
  border: var(--app-line-thin) var(--app-border-soft);
  border-radius: var(--app-control-radius);
}
.ranking li {
  display: grid;
  align-items: center;
  grid-template-columns: auto 1fr auto;
  gap: var(--app-space-2);
  padding-inline: var(--app-space-2);
  border-bottom: var(--app-line-thin) var(--app-border-soft);
  cursor: grab;
}
.ranking li:last-child {
  border-bottom: 0;
}
.status-explainer {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: var(--app-space-2);
  margin-block-end: 0;
}
.status-explainer dt {
  font-weight: var(--app-font-weight-medium);
}
.status-explainer dd {
  margin: 0;
  color: var(--el-text-color-secondary);
}
@media (max-width: 560px) {
  .editor-grid {
    grid-template-columns: 1fr;
  }
}
</style>
