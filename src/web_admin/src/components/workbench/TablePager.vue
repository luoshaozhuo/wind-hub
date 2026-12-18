<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useElementSize } from '@vueuse/core'
import { pageWithPreviousFirstRow } from '../../composables/useTableViewport'

const props = defineProps<{ total: number; pageSize: number; automatic?: boolean }>()
const page = defineModel<number>('currentPage', { required: true })
const capacity = defineModel<number>('capacity', { required: true })
const bar = ref<HTMLElement>()
const { width } = useElementSize(bar)
const compact = computed(() => width.value < 680)
const pages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))
const first = computed(() => (page.value - 1) * props.pageSize + 1)
watch(
  pages,
  (limit) => {
    if (page.value > limit) page.value = limit
  },
  { immediate: true },
)
function choose(value: number) {
  if (!props.automatic) page.value = pageWithPreviousFirstRow(page.value, props.pageSize, value)
  capacity.value = value
}
</script>
<template>
  <footer ref="bar" class="table-pager app-fit-table-footer" aria-label="表格分页">
    <span aria-live="polite"
      >共 {{ total }} 条<template v-if="total && !compact">
        · {{ first }}–{{ Math.min(total, page * pageSize) }}</template
      ></span
    >
    <el-select :model-value="capacity" aria-label="每页条数" size="small" @change="choose">
      <el-option v-if="automatic" :value="0" :label="'自动 (' + pageSize + ')'" />
      <el-option v-for="n in [20, 50, 100]" :key="n" :value="n" :label="n + ' 条/页'" />
    </el-select>
    <el-pagination
      v-if="pages > 1"
      v-model:current-page="page"
      :small="compact"
      :page-size="pageSize"
      :total="total"
      :pager-count="5"
      :layout="compact ? 'prev, slot, next' : 'prev, pager, next, jumper'"
    >
      <span>{{ page }} / {{ pages }}</span>
    </el-pagination>
  </footer>
</template>
<style scoped>
.table-pager {
  width: 100%;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  min-height: calc(var(--app-control-height) + var(--app-space-3));
  padding-top: var(--app-space-2);
  font-size: var(--app-font-label);
  color: var(--app-text-regular);
  font-variant-numeric: tabular-nums;
}
.table-pager > span {
  margin-right: auto;
}
.table-pager > .el-select {
  width: 7rem;
}
</style>
