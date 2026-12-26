<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { type Input } from './database'
import {
  type Catalog,
  type Route,
  outputOptions,
  resolveUnits,
  decodeRoutes,
} from './gatewayMapping'
const props = defineProps<{ catalog: Catalog; device: boolean; locked: boolean }>()
const values = defineModel<Input>('values', { required: true })
const protocol = ref('')
const dcemsModel = computed(
  () =>
    props.catalog.ports.find(
      (p) => p.device === values.value.device_id && ['dcems_g1', 'station_g1'].includes(p.model),
    )?.model,
)
const protocols = computed(() => (dcemsModel.value ? ['modbus'] : ['modbus', 'iec104', 'ads']))
const devices = computed(() => [
  ...new Set(
    props.catalog.ports
      .filter(
        (p) => p.protocol === protocol.value && (!dcemsModel.value || p.model === dcemsModel.value),
      )
      .map((p) => p.device),
  ),
])
watch(
  () => [props.catalog, values.value.device_id],
  () => {
    if (values.value.device_id)
      protocol.value =
        props.catalog.ports.find((p) => p.device === values.value.device_id)?.protocol || ''
  },
  { immediate: true },
)
const routes = computed(() => {
  try {
    return decodeRoutes(values.value.target_mappings)
  } catch {
    return null
  }
})
const picked = ref<string[]>([])
watch(
  () => props.catalog,
  () => {
    picked.value = []
  },
)
const choices = computed(() => {
  const all = routes.value || []
  return all.map((row, i) => {
    const options = outputOptions(
      row,
      props.catalog,
      new Set(all.filter((_, j) => j !== i).map((x) => x.variable_id)),
    )
    const bound = props.catalog.targets.find((t) => t.point === row.variable_id)?.unit
    const selected =
      bound ||
      (picked.value[i] && options.has(picked.value[i]!) ? picked.value[i] : undefined) ||
      (options.size === 1 ? [...options.keys()][0] : undefined)
    return { options, selected, points: options.get(selected || '')?.points || [] }
  })
})
function chooseUnit(i: number, unit: string) {
  picked.value[i] = unit
  change(i, { variable_id: '' })
}
function remove(i: number) {
  picked.value.splice(i, 1)
  save((routes.value || []).filter((_, j) => j !== i))
}
function save(data: Route[]) {
  values.value = { ...values.value, target_mappings: JSON.stringify(data) }
}
function change(index: number, patch: Partial<Route>) {
  save(
    (routes.value || []).map((v, i) => {
      if (i !== index) return v
      const next = { ...v, ...patch }
      if ('source_device_id' in patch || 'source_point_id' in patch) {
        picked.value[i] = ''
        next.variable_id = ''
      }
      next.conversion = resolveUnits(next, props.catalog).conversion || undefined
      return next
    }),
  )
}
function setDevice(device: string | null) {
  values.value = { ...values.value, device_id: device }
}
</script>
<template>
  <div v-if="device" class="gateway-editor">
    <el-select
      v-model="protocol"
      aria-label="输出协议"
      placeholder="输出协议"
      :disabled="locked"
      @change="setDevice(null)"
    >
      <el-option
        v-for="p in protocols"
        :key="p"
        :value="p"
        :label="p === 'modbus' ? 'Modbus TCP' : p === 'iec104' ? 'IEC 60870-5-104' : 'ADS'"
      />
    </el-select>
    <el-select
      :model-value="values.device_id"
      filterable
      :disabled="locked"
      placeholder="输出设备"
      aria-label="输出设备"
      @update:model-value="setDevice"
    >
      <el-option v-for="id in devices" :key="id" :value="id"
    /></el-select>
    <small v-if="protocol && !devices.length">请先配置相应协议的型号和设备</small>
  </div>
  <div v-else-if="routes" class="gateway-editor">
    <span>输出设备 {{ catalog.targets[0]?.device }} · {{ catalog.targets[0]?.protocol }}</span>
    <div v-for="(row, i) in routes" :key="i" class="mapping-row">
      <el-select
        filterable
        aria-label="源设备"
        placeholder="源设备"
        :disabled="locked"
        :model-value="row.source_device_id"
        @change="change(i, { source_device_id: $event, source_point_id: '' })"
        ><el-option v-for="d in new Set(catalog.sources.map((s) => s.device))" :key="d" :value="d"
      /></el-select>
      <el-select
        filterable
        aria-label="源点"
        placeholder="源点"
        :disabled="locked || !row.source_device_id"
        :model-value="row.source_point_id"
        @change="change(i, { source_point_id: $event })"
        ><el-option
          v-for="s in catalog.sources.filter((s) => s.device === row.source_device_id)"
          :key="s.point"
          :value="s.point"
          :label="s.point + ' · ' + s.symbol"
      /></el-select>
      <el-select
        aria-label="输出单位"
        placeholder="输出单位"
        :disabled="locked || !choices[i]?.options.size"
        :model-value="choices[i]?.selected"
        @change="chooseUnit(i, $event)"
      >
        <el-option
          v-for="[unit, item] in choices[i]?.options"
          :key="unit"
          :value="unit"
          :label="item.symbol"
        />
      </el-select>
      <el-select
        filterable
        aria-label="输出变量"
        placeholder="输出变量"
        :disabled="locked || !choices[i]?.selected"
        :model-value="row.variable_id"
        @change="change(i, { variable_id: $event })"
        ><el-option
          v-for="t in choices[i]?.points"
          :key="t.point"
          :value="t.point"
          :label="t.point + ' · ' + t.symbol"
      /></el-select>
      <small v-if="row.source_point_id && !choices[i]?.options.size"
        >此端点没有可用的同类输出点</small
      >
      <el-button :disabled="locked" @click="remove(i)">移除</el-button>
    </div>
    <el-button
      :disabled="locked"
      @click="save([...routes, { source_device_id: '', source_point_id: '', variable_id: '' }])"
      >添加字段映射</el-button
    >
  </div>
  <el-input
    v-else
    v-model="values.target_mappings"
    type="textarea"
    :disabled="locked"
    aria-label="修复映射 JSON"
  />
</template>
<style scoped>
.gateway-editor {
  display: grid;
  width: 100%;
  gap: 8px;
  min-width: 0;
}
.mapping-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(160px, 100%), 1fr));
  gap: 6px;
  border-bottom: 1px solid var(--el-border-color);
  padding-bottom: 8px;
}
</style>
