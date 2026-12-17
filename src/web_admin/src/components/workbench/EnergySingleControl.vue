<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { formatMeasurement } from '../../utils/format'
import { energyUnitTargetLimits } from '../../domain/workbench'
import type { EnergyChannel, EnergyDevice, EnergyOperation } from '../../domain/workbench'

const props = defineProps<{
  devices: readonly EnergyDevice[]
  sample: readonly (number | null)[]
  device: string
  busy: boolean
  deviceLocked?: boolean
}>()
const emit = defineEmits<{
  'update:device': [device: string]
  operation: [value: EnergyOperation, label: string]
}>()
const channels = [
  { id: 'P', label: '有功', unit: 'kW', allocated: 'allocatedKw' },
  { id: 'Q', label: '无功', unit: 'kvar', allocated: 'allocatedKvar' },
] as const
type Channel = (typeof channels)[number]
const unit = computed(() => props.devices.find(({ id }) => id === props.device))
const ready = computed(() => !!unit.value?.communicating && !!unit.value.ready)
const manual = computed(() => unit.value?.generationMode === 'manual')
const drafts = ref<Partial<Record<EnergyChannel, number>>>({})
watch(
  () => props.device,
  () => {
    drafts.value = {}
  },
)

function chooseDevice(value: unknown) {
  const entry = props.devices.find(({ id }) => id === value)
  if (!props.busy && !props.deviceLocked && entry) emit('update:device', entry.id)
}
function toggleEngagement(value: unknown) {
  const current = unit.value
  if (
    !current ||
    props.busy ||
    !ready.value ||
    typeof value !== 'boolean' ||
    value === !manual.value
  )
    return
  emit(
    'operation',
    { action: 'set-unit-engaged', device: current.id, engaged: value },
    current.id + (value ? ' 投入控制' : ' 退出投入'),
  )
}
const power = (value: number | null | undefined, unit: string) =>
  formatMeasurement(value, unit === 'kW' ? 7 : 6) +
  (value == null || !Number.isFinite(value) ? '' : ' ' + unit)
function toggleAuthorization(channel: EnergyChannel) {
  const active = unit.value
  if (!active || props.busy) return
  const turnOn = !active.authorized[channel]
  if (turnOn && (!ready.value || !manual.value)) return
  emit(
    'operation',
    { action: 'set-device-enabled', device: active.id, channel, enabled: turnOn },
    (turnOn ? '启用 ' : '撤销 ') + active.id + ' 的 ' + channel + ' 通道授权',
  )
}
function canEdit(channel: EnergyChannel) {
  return (
    !props.busy &&
    ready.value &&
    manual.value &&
    !!unit.value?.monitor.running &&
    !!unit.value.authorized[channel]
  )
}
function validTarget(channel: EnergyChannel, value: number | undefined): value is number {
  const { min, max } = energyUnitTargetLimits[channel]
  return value !== undefined && Number.isFinite(value) && value >= min && value <= max
}
function send(channel: Channel) {
  const value = drafts.value[channel.id]
  if (!unit.value || !canEdit(channel.id) || !validTarget(channel.id, value)) return
  emit(
    'operation',
    { action: 'set-unit-target', device: unit.value.id, channel: channel.id, target: value },
    '向 ' + unit.value.id + ' 提交' + channel.label + '指令 ' + value + ' ' + channel.unit,
  )
}
const interlock = computed(() => {
  if (!unit.value) return ''
  if (!unit.value.communicating) return '机组通信中断'
  if (!unit.value.ready) return unit.value.reason || '机组不可控'
  if (!manual.value) return '退出投入后可手工设定'
  if (!unit.value.monitor.running) return '机组停机，不能提交功率'
  return ''
})
</script>

<template>
  <section class="energy-unit-controls" aria-label="单机控制">
    <el-form size="small" class="energy-unit-selectors" label-position="top" @submit.prevent>
      <el-form-item label="控制机组">
        <el-select
          :model-value="device"
          aria-label="控制机组"
          :disabled="busy || deviceLocked"
          @update:model-value="chooseDevice"
        >
          <el-option v-for="item in devices" :key="item.id" :label="item.id" :value="item.id" />
        </el-select>
      </el-form-item>
    </el-form>
    <slot name="summary" />
    <div class="unit-engagement-row">
      <label class="app-caption" for="unit-engagement">投入</label>
      <el-switch
        id="unit-engagement"
        aria-label="单机投入"
        :model-value="!!unit && !manual"
        :disabled="busy || !ready"
        @change="toggleEngagement"
      />
    </div>
    <p class="app-caption energy-unit-interlock" role="status">{{ interlock || '\u00a0' }}</p>
    <div v-if="unit" class="energy-unit-channels">
      <section
        v-for="channel in channels"
        :key="channel.id"
        class="energy-unit-channel"
        :aria-label="channel.label + '控制'"
      >
        <header class="energy-unit-channel-head">
          <h3 class="app-panel-title">{{ channel.label }} · {{ channel.id }}</h3>
          <el-button
            link
            size="small"
            :type="unit.authorized[channel.id] ? 'info' : 'primary'"
            :disabled="busy || (!unit.authorized[channel.id] && (!ready || !manual))"
            :aria-label="
              (unit.authorized[channel.id] ? '撤销' : '启用') + ' ' + channel.id + ' 授权'
            "
            @click="toggleAuthorization(channel.id)"
            >{{ unit.authorized[channel.id] ? '撤销授权' : '启用授权' }}</el-button
          >
        </header>
        <dl class="energy-unit-measurement">
          <div>
            <dt class="app-caption">实测</dt>
            <dd>
              {{
                power(unit.communicating ? sample[channel.id === 'P' ? 0 : 1] : null, channel.unit)
              }}
            </dd>
          </div>
          <div>
            <dt class="app-caption">最近设定</dt>
            <dd>{{ power(unit[channel.allocated], channel.unit) }}</dd>
          </div>
        </dl>
        <div class="energy-unit-command">
          <el-input-number
            size="small"
            v-model="drafts[channel.id]"
            :controls="false"
            :title="
              '允许范围 ' +
              energyUnitTargetLimits[channel.id].min +
              ' 至 ' +
              energyUnitTargetLimits[channel.id].max +
              ' ' +
              channel.unit
            "
            :placeholder="'目标（' + channel.unit + '）'"
            :aria-label="'单机' + channel.label + '目标（' + channel.unit + '）'"
            :disabled="!canEdit(channel.id)"
          />
          <el-button
            size="small"
            type="primary"
            :disabled="!canEdit(channel.id) || !validTarget(channel.id, drafts[channel.id])"
            @click="send(channel)"
            >提交{{ channel.label }}</el-button
          >
        </div>
      </section>
    </div>
  </section>
</template>

<style scoped>
.energy-unit-selectors,
.energy-unit-channels {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-lg)), 1fr));
  gap: var(--app-space-3);
}
.energy-unit-selectors .el-form-item {
  margin-bottom: 0;
}
.energy-unit-channels {
  margin-top: var(--app-space-3);
}
.energy-unit-interlock {
  margin-block: var(--app-space-2) 0;
}
.energy-unit-channel {
  min-width: 0;
  padding-block-start: var(--app-space-2);
  border-block-start: var(--app-line-thin) var(--app-border-soft);
}
.energy-unit-channel-head,
.energy-unit-command {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-2);
}
.energy-unit-channel-head {
  justify-content: space-between;
}
.energy-unit-measurement {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--app-space-2);
  margin-block: var(--app-space-2) var(--app-space-3);
}
.energy-unit-measurement dt,
.energy-unit-measurement dd {
  margin-inline: 0;
}
.energy-unit-command .el-input-number {
  flex: 1 1 var(--app-field-width-sm);
  min-width: 0;
}
.unit-engagement-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.energy-unit-measurement dd {
  margin-block: var(--app-space-1) 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-label);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
</style>
