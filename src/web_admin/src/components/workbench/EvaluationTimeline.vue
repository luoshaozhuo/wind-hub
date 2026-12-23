<script setup lang="ts">
import { evaluationStamp as label } from '../../domain/evaluationAnalysis'
import { computed } from 'vue'
import { timeBuckets, type Interval } from '../../domain/evaluationAnalysis'
import type { Summary } from '../../api/evaluations'
const props = defineProps<{ items: Summary[]; range: Interval; ids: string[] }>()
const emit = defineEmits<{ locate: [interval: Interval, device?: string] }>()
const bins = computed(() => timeBuckets(props.items, props.range, props.ids))
const peak = computed(() => Math.max(1, ...bins.value.map((b) => b.total)))
function tick(ms: number) {
  const span = props.range.end - props.range.start
  return span >= 86400000 * 12
    ? label(ms).slice(5, 10)
    : label(ms).slice(11, span < 720000 ? 19 : 16)
}
function segment(b: Interval) {
  return { start: b.start, end: b.end }
}
const colors = ['fail', 'incomplete', 'pass', 'other'] as const
function summary(b: (typeof bins.value)[number], index?: number) {
  const a = index === undefined ? b : b.cells[index]
  return [
    index === undefined ? '全部对象' : props.ids[index],
    label(b.start) + ' 至 ' + label(b.end),
    '共 ' + a.total + ' 条',
    '不合格 ' + a.fail,
    '数据不足 ' + a.incomplete,
    '合格率 ' + a.rate,
  ].join(' · ')
}
</script>
<template>
  <section class="box timeline">
    <div class="heading">
      <strong>事件时间分布</strong><small>柱形统计筛选范围，色块对应当前页设备</small>
      <div class="keys">
        <span class="fail">不合格</span><span class="incomplete">数据不足</span
        ><span class="pass">合格</span><span class="other">其他</span>
      </div>
    </div>
    <div class="scroll">
      <div class="matrix">
        <div class="side">{{ peak }} 次</div>
        <button
          v-for="b in bins"
          :key="b.start"
          class="bar"
          :title="summary(b)"
          :aria-label="summary(b)"
          :disabled="!b.total || range.end - range.start < 12000"
          @click="emit('locate', segment(b))"
        >
          <span v-if="b.total">{{ b.total }}</span>
          <i
            v-for="k in colors"
            :key="k"
            :class="k"
            :style="{
              height:
                (76 * (k === 'other' ? b.total - b.fail - b.pass - b.incomplete : b[k])) / peak +
                '%',
            }"
          ></i>
        </button>
        <div class="side">起始时刻</div>
        <span v-for="b in bins" :key="b.start" :title="label(b.start)">{{ tick(b.start) }}</span>
      </div>
      <div class="heat">
        <div v-for="(device, i) in ids" :key="device" class="matrix row">
          <button class="device" :title="device" @click="emit('locate', range, device)">
            {{ device }}
          </button>
          <button
            v-for="b in bins"
            :key="b.start"
            class="cell"
            :title="summary(b, i)"
            :aria-label="summary(b, i)"
            :disabled="!b.cells[i].total"
            :class="
              !b.cells[i].total
                ? 'empty'
                : b.cells[i].fail
                  ? 'fail'
                  : b.cells[i].incomplete
                    ? 'incomplete'
                    : b.cells[i].pass
                      ? 'pass'
                      : 'other'
            "
            :style="{ '--density': Math.min(84, 23 + b.cells[i].total * 11) + '%' }"
            @click="emit('locate', segment(b), device)"
          >
            {{ b.cells[i].total || '' }}
          </button>
        </div>
      </div>
    </div>
    <small>色块数字为事件数，颜色优先显示不合格，其次为数据不足。空格表示无匹配事件。</small>
  </section>
</template>
<style scoped>
.heading,
.keys {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}
.keys {
  margin-left: auto;
  font-size: 12px;
}
.keys span:before {
  content: '';
  display: inline-block;
  background: var(--tone);
  width: 9px;
  height: 9px;
  border-radius: 2px;
  margin-right: 5px;
}
small,
.side {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.scroll {
  overflow: auto;
  margin: 10px 0;
}
.matrix {
  display: grid;
  grid-template-columns: 100px repeat(12, minmax(0, 1fr));
  gap: 4px;
  min-width: 745px;
  text-align: center;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--el-text-color-secondary);
}
.heat {
  max-height: 266px;
  overflow-y: auto;
  min-width: 745px;
  margin-top: 8px;
}
.row {
  margin-bottom: 3px;
}
.side {
  text-align: left;
}
button {
  color: var(--el-text-color-primary);
  border: 0;
  background: none;
  cursor: pointer;
  padding: 0;
  font: inherit;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
button:disabled {
  cursor: default;
}
button:enabled:hover,
button:focus-visible {
  outline: 1px solid var(--el-color-primary);
  outline-offset: -1px;
  background-color: var(--el-fill-color);
}
.bar {
  height: 115px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: center;
  border-bottom: 1px solid var(--el-border-color);
  gap: 0;
}
.bar span {
  margin-bottom: 3px;
}
.bar i {
  width: 60%;
  max-width: 58px;
  background: var(--tone);
}
.fail {
  --tone: var(--el-color-danger);
}
.incomplete {
  --tone: var(--el-color-warning);
}
.pass {
  --tone: var(--el-color-success);
}
.other {
  --tone: var(--el-color-info);
}
.device {
  text-align: left;
  color: var(--el-text-color-regular);
}
.cell {
  height: 19px;
  border-radius: 3px;
  background: color-mix(in srgb, var(--tone) var(--density), var(--app-bg-surface));
}
.empty {
  background: var(--el-fill-color-light);
}
</style>
