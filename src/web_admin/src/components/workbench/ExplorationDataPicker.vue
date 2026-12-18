<script setup lang="ts">
import TablePager from '../../components/workbench/TablePager.vue'

import { computed, ref, watch } from 'vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
import { getSamples, signalUnit, windowSizes } from '../../domain/exploration'
import type { Selection } from '../../domain/exploration'

defineProps<{ rangeOnly?: boolean }>()

const selection = defineModel<Selection>({ required: true })
const showRows = ref(false)
const rows = computed(() => getSamples(selection.value))
const page = ref(1)
const pageSize = ref(20)
watch(
  selection,
  () => {
    page.value = 1
  },
  { deep: true },
)
const shown = computed(() =>
  rows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
</script>

<template>
  <WorkbenchPanel
    compact
    :title="rangeOnly ? '数据范围' : '分析数据'"
    description="合成数据示例 · 1 Hz 等间隔 · 时间为样例开始后的秒数"
  >
    <template #actions>
      <el-button
        v-if="!rangeOnly"
        size="small"
        :aria-expanded="showRows"
        @click="showRows = !showRows"
        >{{ showRows ? '收起预览' : '预览数据' }}</el-button
      >
      <slot name="actions" />
    </template>
    <el-form class="workbench-query" label-position="top">
      <el-form-item label="设备">
        <el-select v-model="selection.device" aria-label="分析设备">
          <el-option label="WTG-01" value="WTG-01" /><el-option label="WTG-02" value="WTG-02" />
        </el-select>
      </el-form-item>
      <el-form-item label="测点">
        <el-select v-model="selection.signal" aria-label="分析测点">
          <el-option label="有功功率（kW）" value="power" /><el-option
            label="塔筒载荷（kN·m）"
            value="load"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="起点">
        <el-select v-model="selection.start" aria-label="样例起点">
          <el-option
            v-for="start in [0, 30, 60]"
            :key="start"
            :label="start + ' s'"
            :value="start"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="样本窗口">
        <el-select v-model="selection.length" aria-label="样本窗口">
          <el-option v-for="size in windowSizes" :key="size" :label="size + ' 点'" :value="size" />
        </el-select>
      </el-form-item>
    </el-form>
    <div v-if="showRows && !rangeOnly" class="workbench-stack exploration-preview">
      <el-table :data="shown" size="small" aria-label="合成数据预览">
        <el-table-column prop="time" label="相对时间（s）" min-width="108" />
        <el-table-column label="风速（m/s）" min-width="100">
          <template #default="{ row }">{{ row.wind.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column
          :label="'所选信号（' + signalUnit(selection.signal) + '）'"
          min-width="160"
        >
          <template #default="{ row }">{{ row[selection.signal].toFixed(2) }}</template>
        </el-table-column>
      </el-table>
      <TablePager
        v-model:capacity="pageSize"
        v-model:current-page="page"
        :page-size="pageSize"
        :total="rows.length"
      />
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.exploration-preview {
  margin-top: var(--app-space-3);
}
</style>
