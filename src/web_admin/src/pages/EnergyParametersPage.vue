<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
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
const detail = ref(false)
const expanded = ref<Stage | ''>('input')
const modeLabels: Record<Mode, string> = {
  AGC: '自动发电控制',
  AVC: '自动电压控制',
  PFR: '一次调频',
  INR: '惯量响应',
  PVR: '一次调压',
}
function openMode(value: Mode) {
  mode.value = value
  stage.value = 'input'
  expanded.value = 'input'
  detail.value = true
}
function expand(value: unknown) {
  if (value === '') {
    expanded.value = ''
    return
  }
  const next = controlStages.find(([key]) => key === value)?.[0]
  if (next) {
    expanded.value = next
    stage.value = next
  }
}
const device = ref(demoDevices[0]!)
const direction = ref('up')
const deviceChannel = computed(() => channel(mode.value))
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
const deviceScoped = computed(
  () =>
    stage.value === 'capability' ||
    stage.value === 'dispatch' ||
    (stage.value === 'startup' && startupScope.value === 'device'),
)
const selectedChannel = deviceChannel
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
    if (stage.value === 'input') return key !== 'modeEnabled'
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
function persist(next: Record<string, Draft>, message: string) {
  try {
    localStorage.setItem(storeKey, JSON.stringify(next))
    saved.value = next
    ElMessage.success(message)
    return true
  } catch {
    ElMessage.error('无法保存预览参数')
    return false
  }
}
function setModeEnabled(value: Mode, enabled: boolean) {
  if (!WORKBENCH_MOCK || !props.farm) return
  const key = 'input:' + value
  persist(
    { ...saved.value, [key]: { ...saved.value[key], modeEnabled: enabled } },
    enabled ? value + ' 已启用（仅预览）' : value + ' 已停用（仅预览）',
  )
}
function save() {
  if (!WORKBENCH_MOCK || error.value) return
  const key = groupKey.value
  const next = {
    ...saved.value,
    [key]: {
      ...(stage.value === 'input' ? { modeEnabled: saved.value[key]?.modeEnabled ?? false } : {}),
      ...Object.fromEntries(visibleFields.value.map((f) => [f.key, draft.value[f.key]])),
    },
  }
  const opposite = 'allocation:' + mode.value + ':' + (direction.value === 'up' ? 'down' : 'up')
  if (stage.value === 'allocation')
    next[opposite] = { ...next[opposite], allocationCycle: draft.value.allocationCycle }
  if (!persist(next, '预览参数已保存')) return
  if (stage.value === 'allocation' && contexts.value[opposite])
    contexts.value[opposite] = {
      ...contexts.value[opposite],
      allocationCycle: draft.value.allocationCycle,
    }
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader v-if="!detail" compact title="控制参数" />
    <WorkbenchConnection v-if="!WORKBENCH_MOCK" feature="控制参数" />
    <el-empty v-else-if="!farm" description="请先在系统配置中选择风场" />
    <WorkbenchPanel
      v-else-if="!detail"
      compact
      title="控制功能"
      description="启用和参数仅保存在当前风场的浏览器预览中，不影响运行控制。"
    >
      <ul class="energy-modes">
        <li v-for="item in modes" :key="item" class="energy-mode">
          <button
            type="button"
            class="energy-mode-entry"
            :aria-label="item + ' ' + modeLabels[item] + '参数'"
            @click="openMode(item)"
          >
            <strong>{{ item }}</strong>
            <span>{{ modeLabels[item] }}</span>
            <el-icon><ArrowRight /></el-icon>
          </button>
          <el-switch
            :model-value="saved['input:' + item]?.modeEnabled === true"
            :aria-label="'启用' + item + '预览配置'"
            @update:model-value="setModeEnabled(item, $event === true)"
          />
        </li>
      </ul>
    </WorkbenchPanel>
    <template v-else>
      <header class="energy-detail-header">
        <el-button
          text
          :icon="ArrowLeft"
          aria-label="返回控制功能"
          title="返回控制功能"
          @click="detail = false"
        />
        <h1 class="app-section-title">{{ mode }} · {{ modeLabels[mode] }}</h1>
        <el-tag size="small" type="info" effect="plain">
          {{ channel(mode) === 'P' ? '有功 · P' : '无功 · Q' }}
        </el-tag>
      </header>
      <el-collapse
        :model-value="expanded"
        class="energy-chain"
        accordion
        aria-label="控制参数链路"
        @change="expand"
      >
        <el-collapse-item
          v-for="([id, label, description], index) in controlStages"
          :key="id"
          :name="id"
        >
          <template #title>
            <span class="energy-stage-number">{{ String(index + 1).padStart(2, '0') }}</span>
            <span>{{ label }}</span>
          </template>
          <template v-if="expanded === id">
            <p class="app-caption energy-stage-description">{{ description }}</p>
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
                <el-form-item v-if="deviceScoped" label="设备">
                  <el-select v-model="device" aria-label="设备">
                    <el-option
                      v-for="item in demoDevices"
                      :key="item"
                      :value="item"
                      :label="item"
                    />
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
                    :model-value="
                      typeof draft[f.key] === 'number' ? Number(draft[f.key]) : undefined
                    "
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
          </template>
        </el-collapse-item>
      </el-collapse>
    </template>
  </section>
</template>
<style scoped>
.energy-modes {
  display: grid;
  padding: 0;
  margin: 0;
  list-style: none;
}
.energy-mode {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--app-space-3);
  border-block-end: 1px solid var(--app-border-soft);
  padding-inline-end: var(--app-space-2);
}
.energy-mode:last-child {
  border-block-end: 0;
}
.energy-mode-entry {
  display: grid;
  grid-template-columns: 3rem minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--app-space-2);
  min-height: calc(var(--app-control-height) + var(--app-space-3));
  padding: var(--app-space-2);
  border: 0;
  border-radius: var(--app-control-radius);
  text-align: start;
  background: transparent;
  font: inherit;
  color: var(--app-text-regular);
  cursor: pointer;
}
.energy-mode-entry strong {
  color: var(--app-text-primary);
}
.energy-mode-entry:hover,
.energy-mode-entry:focus-visible {
  background: var(--app-bg-subtle);
  color: var(--el-color-primary);
}
.energy-detail-header {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.energy-chain {
  display: grid;
  gap: var(--app-space-2);
  border: 0;
}
.energy-chain :deep(.el-collapse-item) {
  overflow: hidden;
  border: 1px solid var(--app-border);
  border-radius: var(--app-control-radius);
  background: var(--app-bg-surface);
}
.energy-chain :deep(.el-collapse-item__header),
.energy-chain :deep(.el-collapse-item__content) {
  padding-inline: var(--app-space-3);
}
.energy-chain :deep(.el-collapse-item__header) {
  font-size: var(--app-font-panel-title);
  font-weight: 600;
}
.energy-chain :deep(.el-collapse-item__header:not(.is-active)),
.energy-chain :deep(.el-collapse-item__wrap) {
  border-block-end: 0;
}
.energy-stage-number {
  margin-inline-end: var(--app-space-2);
  color: var(--app-text-muted);
  font-variant-numeric: tabular-nums;
}
.energy-stage-description {
  margin-block: var(--app-space-2) var(--app-space-3);
}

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
