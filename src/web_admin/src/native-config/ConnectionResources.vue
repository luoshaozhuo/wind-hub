<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useConfigStore } from '../stores/config'
import { getFarmDraft, workingFarmRows } from '../mocks/configDraft'
import { connectionResourceTables } from './catalog'
import { compatibleCatalog } from './compatibleCatalog'
import { readGraphDictionary, type GraphDictionaryData } from './database'
import CompatibleCatalogPanel from './CompatibleCatalogPanel.vue'
import NativeConfigTable from './NativeConfigTable.vue'

const props = defineProps<{ farm: string; base: string; native: boolean }>()
const store = useConfigStore()
const compatibleDraft = computed(() => (props.native ? undefined : getFarmDraft(props.farm)))
const loaded = ref<{ hash: string; data: GraphDictionaryData }>()
const loading = ref(false)
watch(
  compatibleDraft,
  async (draft, _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    loading.value = false
    if (!draft?.native || draft.bytes.length > 24 * 1024 * 1024) return
    loading.value = true
    try {
      const bytes = Uint8Array.from(atob(draft.bytes), (c) => c.charCodeAt(0))
      const data = await readGraphDictionary(bytes, connectionResourceTables)
      if (active) loaded.value = { hash: draft.hash, data }
    } catch {
      // Compatibility does not invent connection records when this view cannot read them.
    } finally {
      if (active) loading.value = false
    }
  },
  { immediate: true },
)
const views = computed(() => {
  if (props.native) return []
  const draft = compatibleDraft.value
  const catalog = compatibleCatalog(
    workingFarmRows(props.farm, props.base, store),
    draft?.pointCatalog,
    loaded.value?.hash === draft?.hash ? loaded.value?.data : undefined,
  ).byEntity
  return [...(catalog.brokers ?? []), ...(catalog.outputs ?? [])]
})
</script>

<template>
  <NativeConfigTable v-if="native" :tables="connectionResourceTables" guided />
  <el-card v-else v-loading="loading" shadow="never">
    <CompatibleCatalogPanel :views="views" />
  </el-card>
</template>
