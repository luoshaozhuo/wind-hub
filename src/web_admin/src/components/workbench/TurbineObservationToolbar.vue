<script setup lang="ts">
import { Setting } from '@element-plus/icons-vue'
import type { TrendAxisMode } from '../../domain/trendAxisPolicy'
import TurbineColumnSelect from './TurbineColumnSelect.vue'

defineProps<{ ratedAvailable?: boolean }>()
const columns = defineModel<number>('columns', { required: true })
const mode = defineModel<TrendAxisMode>('mode', { required: true })
const shared = defineModel<boolean>('shared', { required: true })
const overlays = defineModel<string[]>('overlays', { required: true })
</script>

<template>
  <div class="observation-tools" aria-label="机组观测工具栏">
    <slot name="scope" />
    <slot name="variables" />
    <el-popover trigger="click" placement="bottom-start" :width="248">
      <template #reference>
        <el-button class="observation-extra" :icon="Setting">额外选项</el-button>
      </template>
      <div class="observation-option-list">
        <div class="observation-option-line">
          <span class="app-caption" title="自适应按窗口内最小值和最大值；固定保持预设上下限">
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
        <div class="observation-option-line">
          <span class="app-caption">统一量程</span>
          <el-switch v-model="shared" size="small" aria-label="全部图统一量程" />
        </div>
        <el-checkbox-group v-model="overlays" aria-label="参考线">
          <el-checkbox v-if="ratedAvailable" value="rated" size="small">额定功率</el-checkbox>
          <el-checkbox value="maximum" size="small">窗口最大值</el-checkbox>
        </el-checkbox-group>
      </div>
    </el-popover>
    <div class="observation-columns">
      <span class="app-caption">每行机组数</span>
      <TurbineColumnSelect v-model="columns" />
    </div>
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
.observation-columns,
.observation-option-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--app-space-2);
}
.observation-columns {
  justify-content: flex-end;
  white-space: nowrap;
}
.observation-option-list {
  display: grid;
  gap: var(--app-space-2);
}
@container (min-width: 52rem) {
  .observation-tools {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) minmax(0, 1fr) max-content;
  }
}
</style>
