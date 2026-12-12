<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import {
  channel,
  controlStages,
  demoDevices,
  draftError,
  fields,
  modes,
  normalizedDraft,
} from '../domain/energyOptions'
import type { Draft, Mode, Stage } from '../domain/energyOptions'

const props = defineProps<{ farm: string }>()
const stage = ref<Stage>('input')
const mode = ref<Mode>('AGC')
const device = ref(demoDevices[0]!)
const direction = ref('up')
const deviceChannel = ref<'P' | 'Q'>('P')
const startupScope = ref('service')
const storeKey = 'windhub.energy-parameters.v1:' + props.farm
function readDrafts(): Record<string, Draft> {
  if (!WORKBENCH_MOCK) return {}
  try {
    const parsed = JSON.parse(localStorage.getItem(storeKey) ?? '{}')
    return typeof parsed === 'object' && parsed && !Array.isArray(parsed) ? parsed : {}
  } catch {
    return {}
  }
}
const saved = ref(readDrafts())
const contexts = ref<Record<string, Draft>>({})
const draft = ref<Draft>({})
const currentStage = computed(() => controlStages.find(([key]) => key === stage.value)!)
const deviceScoped = computed(
  () =>
    stage.value === 'capability' ||
    stage.value === 'dispatch' ||
    (stage.value === 'startup' && startupScope.value === 'device'),
)
const modeScoped = computed(
  () => !deviceScoped.value && (stage.value !== 'startup' || startupScope.value === 'mode'),
)
const selectedChannel = computed(() =>
  deviceScoped.value ? deviceChannel.value : channel(mode.value),
)
const groupKey = computed(() => {
  switch (stage.value) {
    case 'allocation':
      return [stage.value, mode.value, direction.value].join(':')
    case 'capability':
      return [stage.value, device.value].join(':')
    case 'dispatch':
      return [stage.value, device.value, deviceChannel.value].join(':')
    case 'startup':
      return [
        'startup',
        startupScope.value,
        startupScope.value === 'mode'
          ? mode.value
          : startupScope.value === 'device'
            ? device.value + ':' + deviceChannel.value
            : 'all',
      ].join(':')
    default:
      return [stage.value, mode.value].join(':')
  }
})
const visibleFields = computed(() =>
  fields(stage.value, mode.value, draft.value, selectedChannel.value).filter(({ key }) => {
    if (stage.value !== 'startup') return true
    if (startupScope.value === 'mode') return key === 'modeStartup'
    if (startupScope.value === 'device') return key === 'deviceStartup'
    return key !== 'modeStartup' && key !== 'deviceStartup'
  }),
)
function withAllocationCycle(raw: Draft) {
  if (stage.value !== 'allocation') return raw
  return {
    ...raw,
    allocationCycle:
      raw.allocationCycle ??
      saved.value['allocation:' + mode.value + ':' + (direction.value === 'up' ? 'down' : 'up')]
        ?.allocationCycle,
  }
}
watch(
  groupKey,
  (key, old) => {
    if (old) contexts.value[old] = draft.value
    draft.value =
      contexts.value[key] ??
      normalizedDraft(
        stage.value,
        mode.value,
        withAllocationCycle(saved.value[key] ?? {}),
        selectedChannel.value,
      )
  },
  { immediate: true },
)
function update(key: string, value: Draft[string]) {
  const next = { ...draft.value, [key]: value }
  if (visibleFields.value.find((f) => f.key === key)?.options || typeof value === 'boolean') {
    draft.value = normalizedDraft(stage.value, mode.value, next, selectedChannel.value)
  } else draft.value = next
}
const error = computed(
  () =>
    draftError(stage.value, mode.value, draft.value, selectedChannel.value) ||
    (stage.value === 'calculation' &&
    mode.value === 'PFR' &&
    draft.value.pfrTargetMode !== '1' &&
    saved.value['input:PFR']?.targetKind === 'increment'
      ? 'PFR 合成模式 0 和 2 要求绝对有功目标。'
      : '') ||
    (stage.value === 'input' &&
    mode.value === 'PFR' &&
    draft.value.targetKind === 'increment' &&
    ['0', '2'].includes(String(saved.value['calculation:PFR']?.pfrTargetMode))
      ? '当前 PFR 合成模式不接受有功增量。'
      : ''),
)
function reset() {
  draft.value = normalizedDraft(
    stage.value,
    mode.value,
    withAllocationCycle(saved.value[groupKey.value] ?? {}),
    selectedChannel.value,
  )
}
function save() {
  if (!WORKBENCH_MOCK || error.value) return
  const key = groupKey.value
  const next = {
    ...saved.value,
    [key]: Object.fromEntries(visibleFields.value.map((f) => [f.key, draft.value[f.key]])),
  }
  if (stage.value === 'allocation') {
    const opposite = 'allocation:' + mode.value + ':' + (direction.value === 'up' ? 'down' : 'up')
    next[opposite] = { ...next[opposite], allocationCycle: draft.value.allocationCycle }
    if (contexts.value[opposite])
      contexts.value[opposite] = {
        ...contexts.value[opposite],
        allocationCycle: draft.value.allocationCycle,
      }
  }
  try {
    localStorage.setItem(storeKey, JSON.stringify(next))
    saved.value = next
    ElMessage.success('预览参数已保存，未应用到控制台或现场')
  } catch {
    ElMessage.error('无法保存预览参数')
  }
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="控制参数"
      description="按 EnergyManager 控制链路查看和试配。预览参数不会影响运行命令或现场配置。"
    />
    <WorkbenchConnection v-if="!WORKBENCH_MOCK" feature="控制参数" />
    <el-tabs v-else v-model="stage" aria-label="控制参数链路">
      <el-tab-pane v-for="[id, label] in controlStages" :key="id" :label="label" :name="id" lazy>
        <WorkbenchPanel
          v-if="stage === id"
          compact
          :title="currentStage[1]"
          :description="currentStage[2]"
        >
          <el-form label-position="top" @submit.prevent="save">
            <div class="energy-scope">
              <el-form-item v-if="stage === 'startup'" label="许可范围">
                <el-select v-model="startupScope" aria-label="许可范围">
                  <el-option value="service" label="服务" /><el-option
                    value="mode"
                    label="模式"
                  /><el-option value="device" label="设备" />
                </el-select>
              </el-form-item>
              <el-form-item v-if="modeScoped" label="控制模式">
                <el-select v-model="mode" aria-label="控制模式">
                  <el-option
                    v-for="item in modes"
                    :key="item"
                    :value="item"
                    :label="item + ' · ' + channel(item)"
                  />
                </el-select>
              </el-form-item>
              <el-form-item v-if="deviceScoped" label="设备">
                <el-select v-model="device" aria-label="设备">
                  <el-option v-for="item in demoDevices" :key="item" :value="item" :label="item" />
                </el-select>
              </el-form-item>
              <el-form-item v-if="deviceScoped && stage !== 'capability'" label="控制通道">
                <el-select v-model="deviceChannel" aria-label="控制通道">
                  <el-option value="P" label="P · 有功" /><el-option value="Q" label="Q · 无功" />
                </el-select>
              </el-form-item>
              <el-form-item v-if="stage === 'allocation'" label="分配方向">
                <el-select v-model="direction" aria-label="分配方向">
                  <el-option value="up" label="上调" /><el-option value="down" label="下调" />
                </el-select>
              </el-form-item>
            </div>
            <div class="energy-field-grid">
              <el-form-item v-for="f in visibleFields" :key="f.key" :label="f.label">
                <el-select
                  v-if="f.options"
                  :model-value="String(draft[f.key] ?? '')"
                  :aria-label="f.label"
                  @update:model-value="update(f.key, $event)"
                >
                  <el-option
                    v-for="[value, label] in f.options"
                    :key="value"
                    :value="value"
                    :label="label"
                  />
                </el-select>
                <el-switch
                  v-else-if="typeof f.initial === 'boolean'"
                  :model-value="Boolean(draft[f.key])"
                  :aria-label="f.label"
                  @update:model-value="update(f.key, $event)"
                />
                <el-input
                  v-else-if="typeof f.initial === 'string'"
                  :model-value="String(draft[f.key] ?? '')"
                  :aria-label="f.label"
                  @update:model-value="update(f.key, $event)"
                />
                <el-input-number
                  v-else
                  :model-value="typeof draft[f.key] === 'number' ? Number(draft[f.key]) : undefined"
                  :controls="false"
                  :step="f.integer ? 1 : 0.01"
                  :aria-label="f.label"
                  placeholder="未设置"
                  @update:model-value="update(f.key, $event)"
                />
              </el-form-item>
            </div>
            <p v-if="error" class="app-caption" role="alert">{{ error }}</p>
            <div class="energy-actions">
              <el-button @click="reset">恢复已保存</el-button>
              <el-button type="primary" native-type="submit" :disabled="!!error"
                >保存预览参数</el-button
              >
            </div>
          </el-form>
        </WorkbenchPanel>
      </el-tab-pane>
    </el-tabs>
  </section>
</template>
<style scoped>
.energy-scope,
.energy-field-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  gap: 0 var(--app-space-3);
}
.energy-scope:not(:empty) {
  margin-block-end: var(--app-space-3);
  border-block-end: 1px solid var(--app-border);
}
.energy-field-grid .el-input-number {
  width: 100%;
}
.energy-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
