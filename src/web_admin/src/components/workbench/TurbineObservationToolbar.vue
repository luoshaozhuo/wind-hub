<script setup lang="ts">
import { Setting } from '@element-plus/icons-vue'
import type { TrendAxisMode } from '../../domain/trendAxisPolicy'
import type { TrendLaneHeight } from '../../utils/chartTheme'
import TurbineColumnSelect from './TurbineColumnSelect.vue'

defineProps<{ ratedAvailable?: boolean; fixedExpands?: boolean }>()
const columns = defineModel<number>('columns')
const laneHeight = defineModel<TrendLaneHeight>('laneHeight')
const mode = defineModel<TrendAxisMode>('mode', { required: true })
const shared = defineModel<boolean>('shared')
const overlays = defineModel<string[]>('overlays')
</script>

<template>
  <div
    class="observation-tools"
    :class="{ 'is-single': !$slots.scope }"
    aria-label="机组观测工具栏"
    role="group"
  >
    <slot name="scope" />
    <slot name="variables" />
    <el-popover trigger="click" placement="bottom-end" :width="248">
      <template #reference>
        <el-button class="observation-extra" :icon="Setting">绘图选项</el-button>
      </template>
      <div class="observation-option-list">
        <div class="observation-option-line">
          <span
            class="app-caption"
            :title="
              fixedExpands
                ? '自适应按窗口内最小值和最大值；固定从基准量程起，越界时扩展'
                : '自适应按窗口内最小值和最大值；固定保持预设上下限'
            "
          >
            Y 轴范围
          </span>
          <el-segmented
            v-model="mode"
            size="small"
            aria-label="Y 轴范围规则"
            :options="[
              { label: '自适应', value: 'adaptive' },
              { label: '固定', value: 'fixed' },
            ]"
          />
        </div>
        <div v-if="$slots.scope" class="observation-option-line">
          <span class="app-caption">统一量程</span>
          <el-switch v-model="shared" size="small" aria-label="全部图统一量程" />
        </div>
        <div v-if="columns !== undefined" class="observation-option-line">
          <span class="app-caption">每行图数</span>
          <TurbineColumnSelect v-model="columns" label="每行图数" />
        </div>
        <div v-if="laneHeight !== undefined" class="observation-option-line">
          <span class="app-caption">子图高度</span>
          <el-segmented
            v-model="laneHeight"
            size="small"
            aria-label="子图高度"
            :options="[
              { label: '紧凑', value: 'compact' },
              { label: '标准', value: 'standard' },
              { label: '加高', value: 'tall' },
            ]"
          />
        </div>
        <el-checkbox-group v-if="overlays !== undefined" v-model="overlays" aria-label="参考线">
          <el-checkbox v-if="ratedAvailable" value="rated" size="small">额定功率</el-checkbox>
          <el-checkbox value="maximum" size="small">窗口最大值</el-checkbox>
        </el-checkbox-group>
      </div>
    </el-popover>
  </div>
</template>

<style scoped>
.observation-tools {
  display: grid;
  align-items: center;
  gap: var(--app-space-3);
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  margin-block-end: var(--app-space-3);
}
.observation-extra {
  justify-content: flex-start;
  min-inline-size: 0;
}
.observation-option-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
}
.observation-option-list {
  display: grid;
  gap: var(--app-space-2);
}
@container (min-width: 52rem) {
  .observation-tools {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) max-content;
  }
}
.observation-tools.is-single {
  grid-template-columns: minmax(0, var(--app-field-width-lg)) max-content;
  margin-block-end: 0;
}
</style>
