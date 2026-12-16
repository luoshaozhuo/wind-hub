<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Bell, Download, Plus, Promotion, RefreshRight, Upload } from '@element-plus/icons-vue'
import type { WindFarmOption } from '../domain/projectConfig'
import { normalizePreviewId, validPreviewId } from '../mocks/farmCatalog'
import {
  editConfig,
  newReleaseConfig,
  openConfig,
  validateForExport,
  type Snapshot,
} from '../native-config/database'
import {
  nativeDraft,
  nativeError,
  nativeReady,
  nativeMode,
  persistNative,
  toggleNativeMode,
} from '../native-config/store'
import { overviewApi } from '../api/workbench'
import {
  readCompose,
  definitions,
  isModuleRole,
  roleOf,
  repeatable,
  projectOverview,
} from '../domain/composeDeployment'
import {
  displayRuntime,
  getHostObservation,
  OVERVIEW_REFRESH_MS,
  runtimeLabel,
  type Overview,
} from '../domain/overview'
import {
  farmVersions,
  initializeMockService,
  moduleVersionStatus,
  notifyModules,
  pushCurrentDatabase,
  serviceVersion,
  type DeploymentTarget,
} from '../mocks/databaseVersions'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import {
  addFarmToOpenedDatabase,
  canAddFarmToOpenedDatabase,
  bytesOf,
  buildFarmDatabase,
  getFarmDraft,
  inspectFarmDatabase,
  openDatabase,
  replaceOpenDatabase,
  seedDraft,
  type FarmDraft,
} from '../mocks/configDraft'
import { defaultPreset, hasDefaultPreset, loadDefaultPreset } from '../native-config/defaultPreset'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[]; baseId: string }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const native = computed(() => (nativeMode.value ? nativeDraft.value : undefined))
const database = computed(() => native.value ?? openDatabase())
const currentEditable = computed(
  () => !!native.value || (!!openDatabase() && canAddFarmToOpenedDatabase()),
)
const versionState = computed(() => farmVersions(activeSite.value))
const pushed = computed(() => serviceVersion(activeSite.value))
const pendingPush = computed(() => !!database.value && database.value.hash !== pushed.value?.id)
const busy = ref(false)
const syncing = ref(false)
const creatingFarm = ref(false)
const savingFarm = ref(false)
const newFarm = reactive<{
  name: string
  id: string
  basis: 'current' | 'blank'
}>({ name: '', id: '', basis: 'blank' })
function reportError(e: unknown, fallback: string) {
  ElMessage({
    message: e instanceof Error ? e.message : fallback,
    type: 'error',
    duration: 5000,
    grouping: true,
    showClose: true,
  })
}
function openCreateFarm() {
  Object.assign(newFarm, {
    name: '',
    id: '',
    basis: currentEditable.value ? 'current' : 'blank',
  })
  creatingFarm.value = true
}
async function confirmReplacement(title: string, message: string) {
  try {
    await ElMessageBox.confirm(message, title, {
      type: 'warning',
      confirmButtonText: '继续',
      cancelButtonText: '取消',
    })
    return true
  } catch {
    return false
  }
}
async function useNative(next: Snapshot, expected: string | undefined) {
  await persistNative(next, expected)
  toggleNativeMode(true)
}
async function createFarm() {
  if (savingFarm.value || !nativeReady.value) return
  savingFarm.value = true
  const id = normalizePreviewId(newFarm.id)
  const name = newFarm.name.trim()
  const previous = database.value
  const priorNativeHash = nativeDraft.value?.hash
  const oldSite = activeSite.value
  try {
    if (!validPreviewId(id) || !name || name.length > 80) throw Error('请填写有效的风场名称和 ID。')
    if (newFarm.basis === 'current') {
      if (!currentEditable.value) throw Error('请先导入可编辑的配置库。')
      if (props.farms.some((farm) => farm.id === id)) throw Error('风场 ID 已存在。')
      if (native.value) {
        const next = await editConfig(native.value, {
          table: 'dev_farm',
          input: { id, name, enabled: '1' },
        })
        await useNative(next, priorNativeHash)
      } else {
        await addFarmToOpenedDatabase({ id, name })
      }
    } else {
      if (
        previous &&
        !(await confirmReplacement(
          '切换到空白配置库',
          '新库不会继承旧库记录，创建后将作为当前 DB。如需保留当前文件，请先导出。',
        ))
      )
        return
      if (database.value?.hash !== previous?.hash) throw Error('当前 DB 已变化，请重新确认。')
      const blank = await newReleaseConfig()
      const next = await editConfig(blank, { table: 'dev_farm', input: { id, name, enabled: '1' } })
      if (database.value?.hash !== previous?.hash) throw Error('当前 DB 已变化，未替换。')
      await useNative(next, priorNativeHash)
    }
    if (!oldSite || newFarm.basis === 'blank') activeSite.value = id
    auditAttempt('新增风场', id, '修改')('成功')
    creatingFarm.value = false
    ElMessage.success('已新增风场。')
  } catch (e) {
    reportError(e, '新增风场未完成。')
  } finally {
    savingFarm.value = false
  }
}

const storeScope = (id: string) => (id === props.baseId ? '' : id)
const context = ref<Overview>()
function configurationUnits(value: Overview | undefined, id: string) {
  if (!value || !id) return []
  const defs = definitions(readCompose(storeScope(id)))
  return value.units.filter(
    (u) =>
      defs[u.hostname] &&
      roleOf(u.hostname, defs[u.hostname]) === 'configuration' &&
      u.runtime !== 'not-installed',
  )
}
function serviceState(value: Overview | undefined, id: string) {
  if (!id || !value) return { ready: false, reason: '尚未确认服务状态' }
  const configs = configurationUnits(value, id)
  if (configs.length !== 1)
    return { ready: false, reason: configs.length ? '配置服务实例不唯一' : '未部署 Config Service' }
  const unit = configs[0]!
  const runtime = displayRuntime(unit.runtime, getHostObservation(value.hosts, unit.hostId))
  return runtime === 'running'
    ? { ready: true, reason: 'Config Service 运行中（Mock）' }
    : {
        ready: false,
        reason: 'Config Service：' + (runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime]),
      }
}
function targetsFor(value: Overview | undefined, id: string): DeploymentTarget[] {
  if (!value || !id) return []
  const defs = definitions(readCompose(storeScope(id)))
  return value.units
    .filter((u) => {
      const def = defs[u.hostname]
      if (!def || u.runtime === 'not-installed') return false
      const role = roleOf(u.hostname, def)
      return isModuleRole(role) && role !== 'configuration' && !repeatable(role)
    })
    .map((u) => {
      const runtime = displayRuntime(u.runtime, getHostObservation(value.hosts, u.hostId))
      const address = value.hosts.find((host) => host.id === u.hostId)?.address ?? ''
      return {
        id: JSON.stringify([
          u.hostId,
          address,
          u.hostname,
          ...(u.mockInstallId ? [u.mockInstallId] : []),
        ]),
        module: u.title,
        host: u.hostId,
        ready: runtime === 'running',
        reason:
          runtime === 'running'
            ? '已确认加载（Mock）'
            : runtime === 'unreachable'
              ? '不可达'
              : runtimeLabel[runtime],
        runtime: runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime],
      }
    })
}
const configService = computed(() => serviceState(context.value, activeSite.value))
const targets = computed(() => targetsFor(context.value, activeSite.value))
const businessStatuses = computed(() =>
  targets.value.map((target) =>
    moduleVersionStatus(target, versionState.value, database.value?.hash),
  ),
)
const targetStatuses = computed(() => [
  ...configurationUnits(context.value, activeSite.value).map((unit) => {
    const runtime = displayRuntime(
      unit.runtime,
      getHostObservation(context.value!.hosts, unit.hostId),
    )
    return {
      id: unit.id,
      module: 'Config Service',
      host: unit.hostId,
      runtime: runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime],
      loaded: pushed.value?.id ?? '—',
      status: !configService.value.ready
        ? '未确认在线版本'
        : pushed.value
          ? '已接收'
          : '无已确认版本',
    }
  }),
  ...businessStatuses.value,
])
const confirmed = computed(() => businessStatuses.value.filter((target) => target.matches).length)
const publishState = computed(() => {
  if (!context.value) return '未取得部署状态'
  if (!pushed.value) return '尚无已推送版本'
  const evidence = `已发布版本：${confirmed.value}/${targets.value.length} 个业务模块确认`
  if (pendingPush.value) return '当前 DB 未推送 · ' + evidence
  if (
    confirmed.value < targets.value.length &&
    versionState.value.notifications?.versionId !== pushed.value.id
  )
    return '已推送，待通知 · ' + evidence
  return evidence
})
let refreshSequence = 0
async function refreshService(id = activeSite.value, background = false) {
  if (!id || !mounted) return
  const sequence = ++refreshSequence
  if (!background) syncing.value = true
  try {
    const scope = storeScope(id)
    const raw = await overviewApi.snapshot(undefined, scope)
    const value = projectOverview(raw, readCompose(scope), new Date().toISOString(), !scope)
    if (mounted && id === activeSite.value && sequence === refreshSequence) {
      context.value = value
      return value
    }
  } catch {
    if (mounted && id === activeSite.value && sequence === refreshSequence)
      context.value = undefined
  } finally {
    if (mounted && id === activeSite.value && sequence === refreshSequence) syncing.value = false
  }
}
const auditAttempt = useAuditAttempt()
const store = useConfigStore()
const importing = ref(false)
const input = ref<HTMLInputElement>()
let mounted = true
let poll: ReturnType<typeof setInterval> | undefined
let polling = false
onMounted(() => {
  poll = setInterval(async () => {
    if (polling || syncing.value || busy.value || !activeSite.value || document.hidden) return
    polling = true
    try {
      await refreshService(activeSite.value, true)
    } finally {
      polling = false
    }
  }, OVERVIEW_REFRESH_MS)
})
onBeforeUnmount(() => {
  mounted = false
  if (poll) clearInterval(poll)
})
watch(
  activeSite,
  (id) => {
    context.value = undefined
    syncing.value = false
    void refreshService(id)
  },
  { immediate: true },
)
function chooseCurrent(expected: string, next: FarmDraft, source: string) {
  if (!mounted || activeSite.value !== expected) throw Error('当前风场已切换。')
  replaceOpenDatabase({ ...next, origin: { label: source } })
  toggleNativeMode(false)
  activeSite.value = next.farms?.[0]?.id ?? ''
}
async function importDatabase(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  const target = activeSite.value
  if (!file || importing.value || busy.value || savingFarm.value || !nativeReady.value) return
  importing.value = true
  const previous = database.value
  const priorNativeHash = nativeDraft.value?.hash
  const record = auditAttempt('导入 DB', target || '当前 DB', '修改')
  try {
    if (!file.size || file.size > 16 * 1024 * 1024)
      throw Error('请选择不超过 16 MiB 的 SQLite 配置库。')
    const bytes = new Uint8Array(await file.arrayBuffer())
    let imported: Snapshot | undefined
    let legacy: FarmDraft | undefined
    try {
      imported = await openConfig(bytes)
    } catch (nativeError) {
      try {
        legacy = (await inspectFarmDatabase(target, bytes.buffer)).database
      } catch (legacyError) {
        // Preserve the real error for native schemas (including a newer/invalid schema).
        throw legacyError instanceof Error && /原生配置库|原生配置表/.test(legacyError.message)
          ? nativeError
          : legacyError
      }
    }
    if (!mounted || activeSite.value !== target) return
    const hash = imported?.hash ?? legacy?.hash
    if (
      previous &&
      previous.hash !== hash &&
      !(await confirmReplacement(
        '确认整库替换',
        '上传后将完整替换当前 DB，不会推送或通知模块。如需保留当前文件，请先导出。',
      ))
    )
      return
    if (!mounted || activeSite.value !== target || database.value?.hash !== previous?.hash)
      throw Error('当前 DB 或风场已变化，未导入。')
    if (imported) {
      await useNative(imported, priorNativeHash)
      activeSite.value = imported.farms[0]?.id ?? ''
    } else if (legacy) chooseCurrent(target, legacy, '上传 SQLite')
    record('成功')
    ElMessage.success('当前 DB 已整库替换，未推送。')
  } catch (e) {
    if (!mounted) return
    record('失败')
    reportError(e, '导入失败。')
  } finally {
    importing.value = false
  }
}
async function loadExample() {
  if (!hasDefaultPreset || !nativeReady.value || importing.value || busy.value || savingFarm.value)
    return
  const previous = database.value
  const priorNativeHash = nativeDraft.value?.hash
  const previousFarm = activeSite.value
  importing.value = true
  try {
    if (
      previous &&
      !(await confirmReplacement(
        '载入预设 DB',
        '将以离线风光储示例整库替换当前 DB，不会下发。需保留当前配置时，请先导出。',
      ))
    )
      return
    const sample = await loadDefaultPreset()
    if (!mounted || database.value?.hash !== previous?.hash || activeSite.value !== previousFarm)
      throw Error('当前 DB 或风场已变化，未载入示例。')
    await useNative(sample, priorNativeHash)
    activeSite.value = sample.farms[0]?.id ?? ''
    auditAttempt('载入预设 DB', defaultPreset.name, '修改')('成功')
    ElMessage.success('已载入离线示例，未推送。')
  } catch (error) {
    if (mounted) reportError(error, '预设 DB 未载入。')
  } finally {
    importing.value = false
  }
}
async function run(action: (id: string) => Promise<void> | void) {
  const id = activeSite.value
  if (!farm.value || busy.value || importing.value) return
  busy.value = true
  try {
    await action(id)
  } catch (e) {
    if (mounted && activeSite.value === id) reportError(e, '操作未完成。')
  } finally {
    busy.value = false
  }
}
async function refreshOnline(id: string) {
  const next = await refreshService(id)
  if (!mounted || id !== activeSite.value) throw Error('当前风场已切换。')
  const status = serviceState(next, id)
  if (!status.ready) throw Error(status.reason + '，未执行线上操作。')
  return targetsFor(next, id)
}
async function pull() {
  await run(async (id) => {
    try {
      await ElMessageBox.confirm(
        '以 Config Service 的 DB 整库替换当前 DB，不改变各模块加载状态。如需保留现有 DB，请先导出。',
        '从 Config Service 加载 DB',
        { confirmButtonText: '加载', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    await refreshOnline(id)
    let version = serviceVersion(id)
    if (!version && id === props.baseId && store.hydrated) {
      const original = await buildFarmDatabase(id, seedDraft(store))
      const availableTargets = await refreshOnline(id)
      version = initializeMockService(id, original, true, availableTargets)
    }
    if (!version) throw Error('Config Service 尚无已确认版本，请先推送一个版本。')
    const pulled = (
      await inspectFarmDatabase(id, Uint8Array.from(bytesOf(version.database)).buffer)
    ).database
    chooseCurrent(id, pulled, 'Config Service')
    auditAttempt('从 Config Service 加载 DB', id + ' / ' + version.id, '访问')('成功')
    ElMessage.success('已从 Config Service 加载 DB。')
  })
}
async function push() {
  await run(async (id) => {
    const current = getFarmDraft(id)
    if (!current || current.hash === serviceVersion(id)?.id) return
    try {
      await ElMessageBox.confirm('推送当前 DB。此操作不通知模块加载。', '推送到 Config Service', {
        type: 'warning',
        confirmButtonText: '确认推送',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
    await refreshOnline(id)
    if (getFarmDraft(id)?.hash !== current.hash) throw Error('当前 DB 已变化，请重新确认后推送。')
    pushCurrentDatabase(id, current, true)
    auditAttempt('推送 DB', id + ' / ' + current.hash, '修改')('成功')
    ElMessage.success('DB 已推送，尚未通知模块。')
  })
}
async function notify() {
  await run(async (id) => {
    const version = serviceVersion(id)
    if (!version || getFarmDraft(id)?.hash !== version.id) return
    try {
      await ElMessageBox.confirm(
        '通知当前风场的业务模块加载已推送的 DB。未确认的模块保留上次已知 Hash。',
        '通知模块加载',
        { type: 'warning', confirmButtonText: '通知加载', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    const availability = await refreshOnline(id)
    if (getFarmDraft(id)?.hash !== version.id) throw Error('当前 DB 尚未推送，未通知模块。')
    const outcomes = notifyModules(id, version.id, true, availability)
    auditAttempt(
      '通知模块加载版本',
      id + ' / ' + version.id,
      '修改',
    )(outcomes.every((row) => row.state === 'confirmed') ? '成功' : '失败')
    ElMessage.info('已记录每个模块的加载结果。')
  })
}
function download(bytes: Uint8Array, filename: string, title: string) {
  const url = URL.createObjectURL(
    new Blob([Uint8Array.from(bytes)], { type: 'application/x-sqlite3' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = filename + '.sqlite3'
  link.click()
  auditAttempt('下载 SQLite', title, '下载')('成功')
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
async function downloadCurrent() {
  const file = database.value
  if (!file || busy.value) return
  busy.value = true
  try {
    if ('version' in file && 'bytes' in file && typeof file.bytes !== 'string') {
      await validateForExport(file as Snapshot)
      download(file.bytes, (activeSite.value || 'wind-hub') + '-current', '当前 DB')
    } else
      download(bytesOf(file as FarmDraft), (activeSite.value || 'wind-hub') + '-current', '当前 DB')
  } catch (e) {
    reportError(e, '导出失败。')
  } finally {
    busy.value = false
  }
}
const operating = computed(() => busy.value || syncing.value || importing.value)
const canPull = computed(
  () => !native.value && !!farm.value && configService.value.ready && !operating.value,
)
const canPush = computed(() => canPull.value && pendingPush.value)
const canNotify = computed(
  () =>
    canPull.value &&
    !!pushed.value &&
    !pendingPush.value &&
    targets.value.length > 0 &&
    targets.value.some(
      (target) => target.ready && versionState.value.loaded[target.id] !== pushed.value?.id,
    ),
)
</script>

<template>
  <WorkbenchPanel compact title="风场与配置库">
    <div class="project-summary">
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="当前风场" class="farm-field">
          <div class="farm-controls">
            <el-select
              v-model="activeSite"
              class="farm-selector"
              aria-label="当前风场"
              :disabled="!farms.length || importing || busy || savingFarm"
              placeholder="请选择风场"
            >
              <el-option v-for="item in farms" :key="item.id" :label="item.name" :value="item.id" />
            </el-select>
            <el-button
              :icon="Plus"
              :disabled="!nativeReady || importing || busy"
              @click="openCreateFarm"
              >新增风场</el-button
            >
          </div>
        </el-form-item>
      </el-form>
      <div class="db-identity">
        <div class="db-summary">
          <span class="app-caption">DB Hash</span>
          <el-tag v-if="native" size="small" effect="plain" type="info"
            >DB 版本 {{ native.version }}</el-tag
          >
          <el-tag
            v-if="database && activeSite"
            size="small"
            effect="plain"
            :type="pendingPush ? 'warning' : 'success'"
            >{{ pendingPush ? '未推送' : '已推送' }}</el-tag
          >
        </div>
        <span class="app-mono db-hash">{{ database?.hash ?? '—' }}</span>
      </div>
    </div>
    <p v-if="!activeSite" class="app-caption" role="status">
      {{
        database
          ? '当前 DB 没有启用的风场，请先新增风场。'
          : '请导入 DB，或新增风场并创建空白数据库。'
      }}
    </p>
    <div class="db-toolbar">
      <div class="db-action-set" role="group" aria-label="配置文件">
        <span class="app-caption">配置文件</span>
        <div class="db-actions">
          <el-button
            size="small"
            :icon="Upload"
            :type="!database ? 'primary' : undefined"
            :disabled="!nativeReady || busy || savingFarm"
            :loading="importing"
            @click="input?.click()"
            >导入 DB</el-button
          >
          <el-button
            v-if="hasDefaultPreset"
            size="small"
            :disabled="!nativeReady || busy || importing || savingFarm"
            @click="loadExample"
            >载入预设 DB</el-button
          >
          <el-button size="small" :icon="RefreshRight" :disabled="!canPull" @click="pull"
            >从 Config Service 加载 DB</el-button
          >
          <el-button
            size="small"
            :icon="Download"
            :disabled="!database || busy || importing"
            @click="downloadCurrent"
            >导出 DB</el-button
          >
        </div>
      </div>
      <div class="db-action-set" role="group" aria-label="下发生效">
        <span class="app-caption">下发生效</span>
        <div class="db-actions">
          <el-button
            size="small"
            :icon="Promotion"
            :type="canPush && database ? 'primary' : undefined"
            :disabled="!canPush"
            @click="push"
            >推送到 Config Service</el-button
          >
          <el-button
            size="small"
            :icon="Bell"
            :type="canNotify ? 'primary' : undefined"
            :disabled="!canNotify"
            @click="notify"
            >通知模块</el-button
          >
        </div>
      </div>
    </div>
    <el-alert v-if="nativeError && !database" :title="nativeError" type="error" :closable="false" />
    <p v-if="activeSite === defaultPreset.farm_id" class="app-caption">
      离线示例配置。设备、服务和任务默认停用，不连接现场。
    </p>
    <input
      ref="input"
      hidden
      type="file"
      accept=".sqlite,.sqlite3,.db"
      aria-label="选择 SQLite 配置库"
      @change="importDatabase"
    />
    <p v-if="farm && !configService.ready" class="app-caption service-status">
      {{ syncing ? '正在检查 Config Service' : configService.reason }}
    </p>
    <section v-if="activeSite" class="module-section">
      <div class="module-heading">
        <h3 class="app-panel-title">模块当前 Hash</h3>
        <p class="app-caption">{{ publishState }}</p>
      </div>
      <el-table
        :data="targetStatuses"
        size="small"
        empty-text="当前风场没有已部署的配置服务或业务模块"
      >
        <el-table-column prop="module" label="模块" min-width="132" />
        <el-table-column prop="host" label="宿主机" min-width="100" />
        <el-table-column prop="runtime" label="运行状态" min-width="90" />
        <el-table-column label="最后确认的 DB Hash" min-width="230" show-overflow-tooltip>
          <template #default="{ row }"
            ><span class="app-mono">{{ row.loaded }}</span></template
          >
        </el-table-column>
        <el-table-column prop="status" label="配置状态" min-width="146">
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              :type="
                row.status === '已确认' || row.status === '已接收'
                  ? 'success'
                  : row.status === '沿用已发布配置' || row.status === '待通知加载'
                    ? 'info'
                    : 'warning'
              "
              >{{ row.status }}</el-tag
            >
          </template>
        </el-table-column>
      </el-table>
    </section>
  </WorkbenchPanel>
  <el-dialog
    v-model="creatingFarm"
    title="新增风场"
    width="min(28rem, 94vw)"
    :close-on-click-modal="!savingFarm"
    :close-on-press-escape="!savingFarm"
    :show-close="!savingFarm"
  >
    <el-form label-position="top" :disabled="savingFarm" @submit.prevent="createFarm">
      <el-form-item label="风场名称" required
        ><el-input v-model="newFarm.name" maxlength="80" aria-label="风场名称"
      /></el-form-item>
      <el-form-item label="风场 ID" required
        ><el-input
          v-model="newFarm.id"
          maxlength="64"
          aria-label="风场 ID"
          placeholder="例如 east-wind"
      /></el-form-item>
      <el-form-item label="数据库" required>
        <el-radio-group v-model="newFarm.basis" aria-label="数据库来源">
          <el-radio value="current" :disabled="!currentEditable">基于当前数据库</el-radio>
          <el-radio value="blank">新建空白数据库</el-radio>
        </el-radio-group>
      </el-form-item>
      <p v-if="newFarm.basis === 'blank'" class="app-caption">
        使用发布内置的字典和业务点，不继承旧库现场配置。
      </p>
    </el-form>
    <template #footer>
      <el-button :disabled="savingFarm" @click="creatingFarm = false">取消</el-button>
      <el-button type="primary" :loading="savingFarm" @click="createFarm">新增</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.project-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-lg)), 1fr));
  column-gap: var(--app-space-4);
  row-gap: var(--app-space-3);
}
.farm-field {
  margin-block-end: 0;
}
.farm-controls,
.db-summary,
.db-actions,
.module-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
}
.farm-controls {
  width: 100%;
}
.farm-selector {
  flex: 1 1 var(--app-field-width-md);
  min-width: 0;
  max-width: var(--app-field-width-lg);
}
.db-identity {
  display: grid;
  align-content: start;
  gap: var(--app-space-2);
  min-width: 0;
}
.db-hash {
  font-size: var(--app-font-caption);
  overflow-wrap: anywhere;
}
.db-toolbar {
  display: flex;
  flex-wrap: wrap;
  column-gap: var(--app-space-4);
  row-gap: var(--app-space-3);
  margin-block-start: var(--app-space-4);
}
.db-action-set {
  display: grid;
  gap: var(--app-space-2);
  min-width: 0;
}
.db-actions > * {
  margin-inline-start: 0;
}
.service-status {
  margin-block: var(--app-space-2) 0;
}
.module-section {
  border-block-start: 1px solid var(--el-border-color-lighter);
  margin-block-start: var(--app-space-4);
  padding-block-start: var(--app-space-3);
}
.module-heading {
  justify-content: space-between;
  margin-block-end: var(--app-space-2);
}
.module-heading > * {
  margin-block: 0;
}
</style>
