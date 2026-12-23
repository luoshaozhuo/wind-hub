<script setup lang="ts">
import { computed } from 'vue'
import { verdict, type Verdict, type Summary } from '../../api/evaluations'
const props = defineProps<{ items: Summary[]; title: string }>()
const colors: Record<Verdict, string> = {
  PASS: 'success',
  FAIL: 'danger',
  INCOMPLETE: 'warning',
  EXEMPT: 'info',
  REVIEW_PENDING: 'primary',
  NOT_APPLICABLE: 'info',
}
const bars = computed(() => {
  const groups = new Map<string, Record<string, number>>()
  for (const row of props.items) {
    const counts = groups.get(row.target_id) ?? {}
    counts[row.effective_verdict] = (counts[row.effective_verdict] ?? 0) + 1
    groups.set(row.target_id, counts)
  }
  return Array.from(groups, ([id, counts]) => ({
    id,
    counts,
    total: Object.values(counts).reduce((a, b) => a + b, 0),
    tip: Object.entries(counts)
      .map(([k, n]) => verdict(k as Verdict) + ' ' + n)
      .join(' · '),
  })).sort((a, b) => a.id.localeCompare(b.id))
})
const max = computed(() => bars.value.reduce((n, b) => Math.max(n, b.total), 1))
</script>
<template>
  <section class="distribution">
    <header>
      <strong>{{ title }} · {{ items.length }} 条</strong
      ><span v-for="(color, k) in colors" :key="k"
        ><i :style="{ background: 'var(--el-color-' + color + ')' }" />{{
          verdict(k as Verdict)
        }}</span
      >
    </header>
    <div class="bars">
      <div v-for="b in bars" :key="b.id" class="bar" :title="b.id + ' · ' + b.tip">
        <span>{{ b.id }}</span>
        <div>
          <i
            v-for="(color, k) in colors"
            :key="k"
            :style="{
              width: ((b.counts[k] ?? 0) * 100) / max + '%',
              background: 'var(--el-color-' + color + ')',
            }"
          />
        </div>
        {{ b.total }}
      </div>
    </div>
  </section>
</template>
<style scoped>
.distribution {
  grid-column: 1/-1;
  background: var(--app-bg-surface);
  border: 1px solid var(--el-border-color-light);
  border-radius: var(--el-border-radius-base);
  padding: 12px;
  font-size: 13px;
}
header,
.bar,
.bar div {
  display: flex;
  align-items: center;
}
header {
  gap: 14px;
  flex-wrap: wrap;
}
strong {
  margin-right: auto;
  font-size: 15px;
}
header i {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-right: 6px;
}
.bars {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(235px, 1fr));
  gap: 9px 28px;
  max-height: 138px;
  overflow: auto;
}
.bars:not(:empty) {
  margin-top: 12px;
}
.bar {
  gap: 9px;
  font-variant-numeric: tabular-nums;
}
.bar span {
  width: 86px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.bar div {
  flex: 1;
  background: var(--el-fill-color);
  border-radius: 4px;
  height: 8px;
  overflow: hidden;
}
.bar i {
  height: 100%;
}
</style>
