<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { modelOf } from '../domain/devices'
import type { WindFarmOption } from '../domain/projectConfig'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { useIsFetching } from '@tanstack/vue-query'
import { qk } from '../api/queryKeys'

const props = defineProps<{ farms: WindFarmOption[] }>()
const activeSite = defineModel<string>({ required: true })
const store = useConfigStore()
const loadingDevices = useIsFetching({ queryKey: qk.devices })
const loadingDefinitions = useIsFetching({ queryKey: qk.definitions })
const type = ref('')
const page = ref(1)
const pageSize = 20

const rows = computed(() => {
  if (!activeSite.value || !props.farms.some(({ id }) => id === activeSite.value)) return []
  // This instance serves one configured site. Do not associate its devices with a guessed site.
  if (activeSite.value !== store.systemInfo.siteId.trim()) return []
  return store.devices.map((device) => {
    const model = modelOf(store, device)
    const deviceType =
      model?.device_type ??
      store.deviceGroups.find((g) => g.id === device.device_group)?.device_type ??
      ''
    return {
      id: device.device_id,
      type: deviceType,
      typeName: store.deviceTypes.find((t) => t.id === deviceType)?.name || deviceType || '未配置',
      model: model?.model || device.model || '—',
      pointTable: model?.point_table || '—',
      protocol: model?.protocol?.toUpperCase() || '—',
      ip: device.host || '—',
    }
  })
})
const types = computed(() =>
  Array.from(new Map(rows.value.map((row) => [row.type, row.typeName])).entries()),
)
const filtered = computed(() =>
  type.value ? rows.value.filter((row) => row.type === type.value) : rows.value,
)
const paged = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize),
)
watch(activeSite, () => {
  type.value = ''
  page.value = 1
})
watch(type, () => {
  page.value = 1
})
watch(
  () => filtered.value.length,
  (count) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(count / pageSize)))
  },
)
</script>

<template>
  <WorkbenchPanel compact title="风场与设备" description="按当前风场查看设备实例及其点表和协议。">
    <el-form label-position="top" class="project-filters" @submit.prevent>
      <el-form-item label="当前风场">
        <el-select
          v-model="activeSite"
          placeholder="暂无已配置风场"
          class="app-full-width"
          :disabled="!farms.length"
        >
          <el-option v-for="farm in farms" :key="farm.id" :label="farm.name" :value="farm.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="设备类型">
        <el-select v-model="type" class="app-full-width" :disabled="!activeSite">
          <el-option label="全部类型" value="" />
          <el-option
            v-for="[id, label] in types.filter((entry) => entry[0])"
            :key="id"
            :label="label"
            :value="id"
          />
        </el-select>
      </el-form-item>
    </el-form>
    <el-empty v-if="!activeSite" description="当前实例尚未配置风场" :image-size="60" />
    <template v-else>
      <p class="app-caption">显示 {{ filtered.length }} / {{ rows.length }} 台设备</p>
      <el-table
        v-loading="
          (!rows.length && loadingDevices > 0) ||
          (loadingDefinitions > 0 && !store.deviceModels.length)
        "
        :data="paged"
        row-key="id"
        size="small"
        empty-text="没有匹配的设备"
        class="project-roster"
      >
        <el-table-column label="设备编号" prop="id" min-width="130" />
        <el-table-column label="设备类型" prop="typeName" min-width="115" />
        <el-table-column label="设备型号" prop="model" min-width="135" />
        <el-table-column label="绑定点表" prop="pointTable" min-width="148" />
        <el-table-column label="协议" prop="protocol" min-width="90" />
        <el-table-column label="IP 地址" prop="ip" min-width="135" />
      </el-table>
      <div v-if="filtered.length > pageSize" class="pagination">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="filtered.length"
          small
          layout="prev, pager, next"
        />
      </div>
    </template>
  </WorkbenchPanel>
</template>

<style scoped>
.project-filters {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, var(--app-field-width-lg)));
  gap: var(--app-space-3);
}
@media (max-width: 767px) {
  .project-filters {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }
}
</style>
