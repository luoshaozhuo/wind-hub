<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { addPreviewDevice, normalizePreviewId, previewDevices } from '../mocks/farmCatalog'
import { normalizeProbeIp } from '../domain/siteDiagnostics'
import { modelOf } from '../domain/devices'
import { useConfigStore } from '../stores/config'
import ProjectDetailsDrawer from '../components/configuration/ProjectDetailsDrawer.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { useIsFetching } from '@tanstack/vue-query'
import { qk } from '../api/queryKeys'

const props = defineProps<{ siteId: string; siteName: string }>()
const activeSite = computed(() => props.siteId)
const store = useConfigStore()
const loadingDevices = useIsFetching({ queryKey: qk.devices })
const loadingDefinitions = useIsFetching({ queryKey: qk.definitions })
const allTypes = ':all'
const type = ref(allTypes)
const detail = ref<{ kind: 'model' | 'table'; id: string } | null>(null)
const page = ref(1)
const pageSize = 20

const baseId = computed(() => store.systemInfo.siteId.trim())
const editor = ref(false)
const draftSite = ref('')
const error = ref('')
const deviceDraft = reactive({ id: '', ip: '', model: '' })
const models = computed(() =>
  store.deviceModels.filter(
    (model) =>
      model.point_table && store.pointTables.some((table) => table.id === model.point_table),
  ),
)
function openEditor() {
  error.value = ''
  draftSite.value = activeSite.value
  Object.assign(deviceDraft, { id: '', ip: '', model: '' })
  editor.value = true
}
async function saveEditor() {
  error.value = ''
  try {
    if (!editor.value) return
    const site = draftSite.value
    if (!site || site !== activeSite.value) throw new Error('当前风场已切换，请重新打开添加设备。')
    if (site === baseId.value && loadingDevices.value > 0 && !store.devices.length)
      throw new Error('正在读取当前风场的设备编号，请稍后重试。')
    const host = normalizeProbeIp(deviceDraft.ip.trim())
    const model = models.value.find(({ id }) => id === deviceDraft.model)
    if (!host || !model) throw new Error('请选择设备型号并填写有效的 IP 地址。')
    const defaultPort = model.connection_defaults.port
    addPreviewDevice(
      site,
      {
        device_id: normalizePreviewId(deviceDraft.id),
        model: model.id,
        device_group: '',
        host,
        ...(Number.isInteger(defaultPort) ? { port: Number(defaultPort) } : {}),
        extensions: {},
        enabled: true,
      },
      site === baseId.value ? store.devices : [],
    )
    editor.value = false
    type.value = allTypes
    await nextTick()
    page.value = Math.ceil(rows.value.length / pageSize)
    ElMessage.success('已添加到当前风场')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '保存失败'
  }
}
const rows = computed(() =>
  previewDevices(activeSite.value, baseId.value, store.devices).map((device) => {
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
      modelId: model?.id,
      tableId: store.pointTables.some((t) => t.id === model?.point_table)
        ? model?.point_table
        : undefined,
      pointTable: model?.point_table || '—',
      protocol: model?.protocol?.toUpperCase() || '—',
      ip: device.host || '—',
    }
  }),
)
const types = computed(() =>
  Array.from(new Map(rows.value.map((row) => [row.type, row.typeName])).entries()),
)
const filtered = computed(() =>
  type.value === allTypes ? rows.value : rows.value.filter((row) => row.type === type.value),
)
const paged = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize),
)
watch(activeSite, () => {
  editor.value = false
  type.value = allTypes
  detail.value = null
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
  <WorkbenchPanel
    compact
    title="设备配置"
    :description="siteName ? '当前风场：' + siteName : '按当前风场查看设备实例及其点表和协议。'"
  >
    <template #actions>
      <el-button type="primary" :disabled="!activeSite || !models.length" @click="openEditor">
        添加设备
      </el-button>
    </template>
    <el-form label-position="top" class="project-filters" @submit.prevent>
      <el-form-item label="设备类型">
        <el-select v-model="type" class="app-full-width" :disabled="!activeSite">
          <el-option label="全部" :value="allTypes" />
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
      <p class="app-caption">Mock 新增记录仅保存于本浏览器，不写入配置库。</p>
      <p class="app-caption">显示 {{ filtered.length }} / {{ rows.length }} 台设备</p>
      <el-table
        v-loading="
          (activeSite === baseId && !rows.length && loadingDevices > 0) ||
          (loadingDefinitions > 0 && !store.deviceModels.length)
        "
        :data="paged"
        row-key="id"
        size="small"
        :empty-text="rows.length ? '没有匹配的设备' : '当前风场没有设备，可点击添加设备'"
        class="project-roster"
      >
        <el-table-column label="设备编号" prop="id" min-width="130" />
        <el-table-column label="设备类型" prop="typeName" min-width="115" />
        <el-table-column label="设备型号" min-width="135">
          <template #default="{ row }">
            <el-button
              v-if="row.modelId"
              link
              type="primary"
              :aria-label="'查看设备型号 ' + row.model"
              @click="detail = { kind: 'model', id: row.modelId }"
              >{{ row.model }}</el-button
            >
            <span v-else>{{ row.model }}</span>
          </template>
        </el-table-column>
        <el-table-column label="绑定点表" min-width="148">
          <template #default="{ row }">
            <el-button
              v-if="row.tableId"
              link
              type="primary"
              :aria-label="'查看点表 ' + row.pointTable"
              @click="detail = { kind: 'table', id: row.tableId }"
              >{{ row.pointTable }}</el-button
            >
            <span v-else>{{ row.pointTable }}</span>
          </template>
        </el-table-column>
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
  <ProjectDetailsDrawer v-model="detail" />
  <el-dialog v-model="editor" title="添加设备" width="min(440px, 94vw)">
    <el-form label-position="top" @submit.prevent="saveEditor">
      <p class="app-caption">当前风场：{{ siteName }}</p>
      <el-form-item label="设备编号"
        ><el-input v-model="deviceDraft.id" maxlength="64" placeholder="例如 wtg-001"
      /></el-form-item>
      <el-form-item label="设备型号">
        <el-select v-model="deviceDraft.model" filterable class="app-full-width">
          <el-option
            v-for="model in models"
            :key="model.id"
            :value="model.id"
            :label="model.model || model.id"
          />
        </el-select>
      </el-form-item>
      <p v-if="deviceDraft.model" class="app-caption">
        协议和点表随型号绑定：{{
          models.find(({ id }) => id === deviceDraft.model)?.protocol.toUpperCase()
        }}
        · {{ models.find(({ id }) => id === deviceDraft.model)?.point_table }}
      </p>
      <el-form-item label="IP 地址"
        ><el-input v-model="deviceDraft.ip" placeholder="例如 192.0.2.10"
      /></el-form-item>
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
    </el-form>
    <template #footer>
      <el-button @click="editor = false">取消</el-button>
      <el-button type="primary" @click="saveEditor">添加设备</el-button>
    </template>
  </el-dialog>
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
