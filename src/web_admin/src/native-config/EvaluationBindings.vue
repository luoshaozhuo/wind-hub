<script setup lang="ts">
import { computed, ref, toRaw } from 'vue'
const props = defineProps<{ devices: string[]; points: string[]; units: string[] }>()
const model = defineModel<string>()
interface Binding {
  device_id: string
  role: string
  business_point_id: string
  unit: string
  period_ms: number
  max_gap_ms: number
}
const rows = computed<Binding[]>(() => JSON.parse(model.value || '[]'))
const active = ref(-1)
const keys = ['device_id', 'role', 'business_point_id', 'unit'] as const
const labels = { device_id: '设备', role: '信号角色', business_point_id: '业务测点', unit: '单位' }
const roles: Record<string, string> = {
  target: '目标功率',
  actual: '实测功率',
  wind: '风速',
  meter: '计量功率',
}
const options = computed(() => ({
  device_id: props.devices,
  role: Object.keys(roles),
  business_point_id: props.points,
  unit: props.units,
}))
function update(index: number, patch: Partial<Binding>) {
  model.value = JSON.stringify(
    rows.value.map((row, i) => (i === index ? { ...row, ...patch } : row)),
  )
}
function add() {
  active.value = 0
  model.value = JSON.stringify([
    {
      device_id: props.devices.length === 1 ? props.devices[0] : '',
      role: '',
      business_point_id: '',
      unit: '',
      period_ms: 100,
      max_gap_ms: 300,
    },
    ...rows.value,
  ])
}
function remove(index: number) {
  model.value = JSON.stringify(rows.value.filter((_, i) => index !== i))
  active.value = -1
}
</script>
<template>
  <div style="width: 100%">
    <el-button link type="primary" @click="add">＋ 添加测点</el-button>
    <span class="app-caption">共 {{ rows.length }} 条 · 点击行编辑，保存任务后生效</span>
    <el-table
      size="small"
      :data="rows"
      max-height="300"
      @row-click="(r: Binding) => (active = rows.indexOf(toRaw(r)))"
      show-overflow-tooltip
    >
      <el-table-column
        v-for="k in keys"
        :key="k"
        :label="labels[k]"
        :min-width="k === 'business_point_id' ? 190 : 125"
      >
        <template #default="{ row, $index }">
          <el-select
            v-if="active === $index"
            :model-value="row[k]"
            filterable
            :allow-create="k === 'role'"
            @update:model-value="update($index, { [k]: $event })"
          >
            <el-option
              v-for="v in options[k]"
              :key="v"
              :value="v"
              :label="k === 'role' ? roles[v] : v"
            />
          </el-select>
          <template v-else>{{ k === 'role' ? (roles[row[k]] ?? row[k]) : row[k] }}</template>
        </template></el-table-column
      >
      <el-table-column
        v-for="k in ['period_ms', 'max_gap_ms'] as const"
        :key="k"
        :label="k === 'period_ms' ? '周期(ms)' : '最大间隔(ms)'"
        width="112"
      >
        <template #default="{ row, $index }"
          ><el-input-number
            v-if="active === $index"
            style="width: 100%"
            :controls="false"
            :min="1"
            :precision="0"
            :model-value="row[k]"
            @update:model-value="update($index, { [k]: $event })"
          /><template v-else>{{ row[k] }}</template></template
        >
      </el-table-column>
      <el-table-column width="60"
        ><template #default="{ $index }"
          ><el-button link type="danger" @click.stop="remove($index)">移除</el-button></template
        ></el-table-column
      >
    </el-table>
  </div>
</template>
