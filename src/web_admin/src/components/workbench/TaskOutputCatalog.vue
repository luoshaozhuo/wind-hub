<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useConfigStore } from '../../stores/config'
import { getFarmDraft, workingFarmRows } from '../../mocks/configDraft'
import { compatibleCatalog } from '../../native-config/compatibleCatalog'
import { readGraphDictionary, type GraphDictionaryData } from '../../native-config/database'
import CompatibleCatalogPanel from '../../native-config/CompatibleCatalogPanel.vue'

const props = defineProps<{ farm: string; base: string }>()
const store = useConfigStore()
const draft = computed(() => getFarmDraft(props.farm))
const loaded = ref<{ hash: string; data: GraphDictionaryData }>()
const loading = ref(false)
watch(
  [() => props.farm, draft],
  async ([, file], _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    loaded.value = undefined
    loading.value = false
    if (!file?.native || file.bytes.length > 24 * 1024 * 1024) return
    loading.value = true
    try {
      const bytes = Uint8Array.from(atob(file.bytes), (code) => code.charCodeAt(0))
      const data = await readGraphDictionary(bytes, ['inst_sink'])
      if (active) loaded.value = { hash: file.hash, data }
    } catch {
      // A compatible-only source never gains native write access.
    } finally {
      if (active) loading.value = false
    }
  },
  { immediate: true },
)
const views = computed(
  () =>
    compatibleCatalog(
      workingFarmRows(props.farm, props.base, store),
      draft.value?.pointCatalog,
      loaded.value?.hash === draft.value?.hash ? loaded.value?.data : undefined,
    ).byEntity.outputs ?? [],
)
</script>

<template>
  <CompatibleCatalogPanel v-loading="loading" :views="views" />
</template>
