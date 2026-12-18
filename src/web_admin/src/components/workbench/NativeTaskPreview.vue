<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { NativeTaskKind } from '../../native-config/nativeFarmDatabase'
import { getFarmDraft, previewNativeTasks } from '../../native-config/configDraft'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{ farm: string; kind: NativeTaskKind }>()
const labels = {
  gateway: { title: '网关任务', detail: '设备实例', binding: '监听地址' },
  commander: { title: '指令任务', detail: '设备实例', binding: '关联网关任务' },
  generator: { title: '数据生成任务', detail: '场景说明', binding: '' },
} as const
const columns = computed(() => labels[props.kind])
const draft = computed(() => (props.farm ? getFarmDraft(props.farm) : undefined))
const rows = ref<Awaited<ReturnType<typeof previewNativeTasks>>>([])
const loading = ref(false)
const error = ref('')
watch(
  [draft, () => props.farm, () => props.kind],
  async ([database, farm, kind], _, onCleanup) => {
    let current = true
    onCleanup(() => {
      current = false
    })
    rows.value = []
    error.value = ''
    loading.value = Boolean(farm && database?.native)
    if (!farm || !database?.native) return
    try {
      const result = await previewNativeTasks(database, farm, kind)
      if (current) rows.value = result
    } catch (cause) {
      if (current) error.value = cause instanceof Error ? cause.message : '任务读取失败。'
    } finally {
      if (current) loading.value = false
    }
  },
  { immediate: true },
)
</script>

<template>
  <WorkbenchPanel compact :title="columns.title">
    <template #actions>
      <el-tag size="small" type="info" effect="plain">只读预览</el-tag>
    </template>
    <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
    <el-empty v-else-if="!farm" description="请先在基本配置选择风场" :image-size="52" />
    <el-empty
      v-else-if="!draft?.native"
      description="当前配置格式没有保存此类任务。"
      :image-size="52"
    />
    <el-table
      v-else
      v-loading="loading"
      :data="rows"
      row-key="id"
      empty-text="当前风场没有此类任务"
    >
      <el-table-column prop="id" label="任务编号" min-width="170" />
      <el-table-column prop="service" label="服务实例" min-width="155" />
      <el-table-column prop="detail" :label="columns.detail" min-width="155" />
      <el-table-column
        v-if="columns.binding"
        prop="binding"
        :label="columns.binding"
        min-width="155"
      />
      <el-table-column label="启用" width="76">
        <template #default="{ row }">{{ row.enabled ? '启用' : '停用' }}</template>
      </el-table-column>
    </el-table>
  </WorkbenchPanel>
</template>
