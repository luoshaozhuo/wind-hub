<script setup lang="ts">
import { computed, ref } from 'vue'
import type { CompatibilityCatalog } from './compatibleCatalog'
const props = defineProps<{
  views: CompatibilityCatalog['byEntity'][string]
  entity: string
  referenceStatus?: '' | 'loading' | 'unavailable'
}>()
const selected = ref('')
const query = ref('')
const page = ref(1)
const size = 25
const active = computed(() => props.views.find((v) => v.key === selected.value) ?? props.views[0])
const matches = computed(() => {
  const term = query.value.trim().toLowerCase()
  return (active.value?.rows ?? []).filter(
    (r) =>
      !term || [r.name, r.detail, r.unit, r.dtype].some((v) => v?.toLowerCase().includes(term)),
  )
})
const slice = computed(() => matches.value.slice((page.value - 1) * size, page.value * size))
const note = computed(() =>
  active.value?.reference
    ? '来自随版本发布的字典，仅供查阅，未写入当前 DB。'
    : ({
        standards: '显示当前配置中可读取的协议与类型；兼容视图不读取当前 DB 的 IEC 104 传送原因。',
        units: '当前配置支持查看单位，不保存独立的物理量与换算字典。',
        business: '显示当前配置中已有的业务点；缺少定义的字段用「—」表示。',
        brokers: '当前配置格式不保存独立的消息代理记录。',
        outputs: '目标来自当前风场的分发任务，可在「任务配置 → 分发任务」调整。',
      }[props.entity] ?? ''),
)
</script>

<template>
  <div class="compatible-catalog">
    <div class="catalog-toolbar">
      <el-select
        v-if="views.length > 1"
        v-model="selected"
        :placeholder="active?.title"
        aria-label="字典分类"
        @change="page = 1"
      >
        <el-option v-for="v in views" :key="v.key" :label="v.title" :value="v.key" />
      </el-select>
      <el-input
        v-model="query"
        aria-label="搜索当前字典"
        placeholder="搜索"
        clearable
        @input="page = 1"
      />
      <el-tag effect="plain" type="info">{{
        active?.reference ? '发布参考 · 只读' : '当前配置 · 只读'
      }}</el-tag>
    </div>
    <p class="app-caption">{{ note }}</p>
    <p v-if="referenceStatus" class="app-caption" role="status">
      {{
        referenceStatus === 'loading'
          ? '正在读取 IEC 104 发布参考…'
          : '暂时无法读取 IEC 104 发布参考。'
      }}
    </p>
    <el-table
      :data="slice"
      max-height="490"
      :empty-text="
        entity === 'standards' && !active?.reference
          ? '当前视图未读取到此类记录'
          : '当前配置没有此类记录'
      "
    >
      <el-table-column prop="name" label="编号" min-width="150" />
      <el-table-column label="说明" min-width="145">
        <template #default="{ row }">{{ row.detail || '—' }}</template>
      </el-table-column>
      <template v-if="entity === 'business'">
        <el-table-column label="单位" min-width="88"
          ><template #default="{ row }">{{ row.unit || '—' }}</template></el-table-column
        >
        <el-table-column label="类型" min-width="88"
          ><template #default="{ row }">{{ row.dtype || '—' }}</template></el-table-column
        >
      </template>
    </el-table>
    <el-pagination
      v-if="matches.length > size"
      v-model:current-page="page"
      :page-size="size"
      :total="matches.length"
      layout="total, prev, pager, next"
    />
  </div>
</template>

<style scoped>
.catalog-toolbar {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}
.catalog-toolbar .el-select,
.catalog-toolbar .el-input {
  width: min(220px, 100%);
}
</style>
