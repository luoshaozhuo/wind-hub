<script setup lang="ts">
import GatewayFields from './GatewayFields.vue'
import type { Catalog } from './gatewayMapping'
import { modelTypes } from './configMap'
import { fieldTitles, graphFieldTitle, type Table } from './catalog'
import type { Input, Column } from './database'
defineProps<{
  gateway?: Catalog
  table?: Table
  columns: Column[]
  options: Record<string, string[]>
  unitSymbols?: Record<string, string>
  editing?: boolean
  locked?: string[]
  free?: string[]
  presets?: boolean
}>()
const values = defineModel<Input>('values', { required: true })
function update(name: string, value: string | null | undefined) {
  values.value = { ...values.value, [name]: value ?? null }
}
const emit = defineEmits<{ fieldChange: [name: string, value: string | null | undefined] }>()
const choices: Record<string, string[]> = {
  target_type: ['kafka', 'redis', 'gateway', 'modbus_tcp'],
  protocol: ['ads', 'iec104', 'modbus'],
  data_level: ['raw', 'protocol', 'business'],
  delivery_mode: ['realtime', 'reliable'],
  device_type: Object.keys(modelTypes),
  policy: ['periodic', 'on_change', 'change_with_heartbeat'],
}
const longFields = new Set([
  'description',
  'target_mappings',
  'scenario',
  'model_parameters',
  'control',
  'type_mapping',
])
</script>
<template>
  <div class="native-field-grid" :class="{ 'business-fields': table === 'pt_business_point' }">
    <el-form-item
      v-for="c in columns"
      :key="c.name"
      :class="{
        'native-field-wide':
          longFields.has(c.name) || (table === 'pt_business_point' && c.name === 'name'),
      }"
      :label="
        table === 'inst_sink_ext_gateway' && c.name === 'gateway_id'
          ? '网关任务'
          : graphFieldTitle(table ?? '', c.name)
      "
      :required="c.required && c.defaultSql === null"
    >
      <GatewayFields
        v-if="
          gateway &&
          ((table === 'task_gateway' && c.name === 'device_id') ||
            (table === 'task_delivery' && c.name === 'target_mappings' && gateway.gateway))
        "
        :catalog="gateway"
        :device="table === 'task_gateway'"
        :locked="!!locked?.includes(c.name)"
        v-model:values="values"
      />
      <el-select
        v-else-if="c.name === 'enabled'"
        :model-value="values[c.name]"
        @update:model-value="update(c.name, $event)"
        :aria-label="fieldTitles[c.name]"
        clearable
        :disabled="locked?.includes(c.name)"
        :placeholder="c.defaultSql === '1' ? '默认启用' : '默认停用'"
        ><el-option value="1" label="启用" /><el-option value="0" label="停用"
      /></el-select>
      <el-select
        v-else-if="c.name === 'device_type' && presets"
        :model-value="values[c.name]"
        @update:model-value="update(c.name, $event)"
        :aria-label="fieldTitles[c.name]"
        filterable
        allow-create
        default-first-option
      >
        <el-option
          v-for="(label, value) in modelTypes"
          :key="value"
          :value="value"
          :label="label"
        />
      </el-select>
      <el-select-v2
        v-else-if="
          !free?.includes(c.name) &&
          ((c.reference && options[c.reference.join('.')]) ||
            (c.name !== 'device_type' || presets ? choices[c.name] : undefined))
        "
        :model-value="values[c.name]"
        @update:model-value="update(c.name, $event)"
        :aria-label="fieldTitles[c.name] ?? c.name"
        :options="
          (
            (c.reference && options[c.reference.join('.')]) ||
            (c.name !== 'device_type' || presets ? choices[c.name] : undefined) ||
            []
          ).map((v) => ({
            value: v,
            label:
              c.name === 'device_type'
                ? (modelTypes[v] ?? v)
                : c.reference?.[0] === 'meta_unit' && unitSymbols?.[v] && unitSymbols[v] !== v
                  ? v + ' · ' + unitSymbols[v]
                  : v,
          }))
        "
        filterable
        clearable
        :placeholder="c.reference?.[0] === 'meta_unit' ? '请选择单位' : '请选择'"
        :disabled="(editing && c.key > 0) || locked?.includes(c.name)"
        @change="(value: string | null | undefined) => emit('fieldChange', c.name, value)"
      />
      <el-input
        v-else
        :model-value="values[c.name]"
        @update:model-value="update(c.name, $event)"
        :aria-label="fieldTitles[c.name] ?? c.name"
        :type="longFields.has(c.name) || c.type === 'BLOB' ? 'textarea' : 'text'"
        :rows="table === 'pt_business_point' && c.name === 'description' ? 3 : undefined"
        :disabled="(editing && c.key > 0) || locked?.includes(c.name)"
        :placeholder="c.type === 'BLOB' ? '十六进制' : (c.defaultSql ?? undefined)"
      />
    </el-form-item>
  </div>
</template>
<style scoped>
.native-field-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(215px, 100%), 1fr));
  gap: 0 0.9rem;
}
.native-field-wide {
  grid-column: 1 / -1;
}
.native-field-grid :deep(.el-select),
.native-field-grid :deep(.el-select-v2) {
  width: 100%;
}
</style>
