<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { WindFarmOption } from '../domain/projectConfig'
import { overviewApi } from '../api/workbench'
import {
  readCompose,
  definitions,
  isModuleRole,
  roleOf,
  repeatable,
} from '../domain/composeDeployment'
import { getHostObservation, type Overview } from '../domain/overview'
import {
  farmVersions,
  initializeMockService,
  notifyModules,
  pushCurrentDatabase,
  serviceVersion,
  type DeploymentTarget,
} from '../mocks/databaseVersions'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import {
  bytesOf,
  buildFarmDatabase,
  getFarmDraft,
  inspectFarmDatabase,
  openDatabase,
  reconcileDatabaseFarm,
  replaceOpenDatabase,
  seedDraft,
  type FarmDraft,
  saveFarmDraft,
} from '../mocks/configDraft'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[]; baseId: string }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const database = computed(() => openDatabase() ?? getFarmDraft(activeSite.value))
const versionState = computed(() => farmVersions(activeSite.value))
const pushed = computed(() => serviceVersion(activeSite.value))
const pendingPush = computed(() => !!database.value && database.value.hash !== pushed.value?.id)
const busy = ref(false)
const syncing = ref(false)
const msg = ref('')
const storeScope = (id: string) => (id === props.baseId ? '' : id)
const context = ref<Overview>()
function serviceState(value: Overview | undefined, id: string) {
  if (!id || !value) return { ready: false, reason: '尚未确认服务状态' }
  const plan = readCompose(storeScope(id))
  const defs = definitions(plan)
  const configs = value.units.filter(
    (u) =>
      defs[u.hostname] &&
      roleOf(u.hostname, defs[u.hostname]) === 'configuration' &&
      u.runtime !== 'not-installed',
  )
  if (configs.length !== 1)
    return { ready: false, reason: configs.length ? '配置服务实例不唯一' : '未部署 Configuration' }
  const unit = configs[0]!
  if (getHostObservation(value.hosts, unit.hostId) !== 'reachable')
    return { ready: false, reason: '配置服务所在主机不可达或未检测' }
  return unit.runtime === 'running'
    ? { ready: true, reason: 'Configuration 运行中（Mock）' }
    : { ready: false, reason: 'Configuration 未运行或状态未知' }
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
      const reachable = getHostObservation(value.hosts, u.hostId) === 'reachable'
      const ready = reachable && u.runtime === 'running'
      const address = value.hosts.find((host) => host.id === u.hostId)?.address ?? ''
      return {
        id: JSON.stringify([u.hostId, address, u.hostname]),
        module: u.title,
        host: u.hostId,
        ready,
        reason: ready
          ? '已确认加载（Mock）'
          : reachable
            ? '模块未运行或状态未知'
            : '主机不可达或未检测',
      }
    })
}
const configService = computed(() => serviceState(context.value, activeSite.value))
const targets = computed(() => targetsFor(context.value, activeSite.value))
const targetStatuses = computed(() =>
  targets.value.map((target) => {
    const oldId = versionState.value.loaded[target.id]
    const checked = versionState.value.notifications?.outcomes.find(
      (outcome) => outcome.id === target.id,
    )
    return {
      ...target,
      loaded: oldId ?? '—',
      matches: !!pushed.value && oldId === pushed.value.id,
      status:
        checked?.state === 'unavailable'
          ? checked.reason
          : pushed.value && oldId === pushed.value.id
            ? '已确认'
            : pushed.value
              ? '待加载'
              : '未确认',
    }
  }),
)
const confirmed = computed(() => targetStatuses.value.filter((target) => target.matches).length)
const publishState = computed(() =>
  pendingPush.value
    ? '下表保留各模块上次确认的 Hash'
    : !pushed.value
      ? '尚未推送'
      : versionState.value.notifications?.versionId !== pushed.value.id
        ? '已推送，待通知'
        : targets.value.length && confirmed.value === targets.value.length
          ? '全部模块已确认生效'
          : '部分模块未确认加载',
)
async function refreshService(id = activeSite.value) {
  if (!id || !mounted) return
  syncing.value = true
  try {
    const value = await overviewApi.snapshot(undefined, storeScope(id))
    if (mounted && id === activeSite.value) {
      context.value = value
    }
    return value
  } catch {
    if (mounted && id === activeSite.value) context.value = undefined
  } finally {
    if (mounted && id === activeSite.value) syncing.value = false
  }
}
const auditAttempt = useAuditAttempt()
const store = useConfigStore()
const importError = ref('')
const importing = ref(false)
const input = ref<HTMLInputElement>()
let mounted = true
onBeforeUnmount(() => {
  mounted = false
})
watch(
  activeSite,
  (id) => {
    context.value = undefined
    importError.value = ''
    msg.value = ''
    void refreshService(id)
  },
  { immediate: true },
)
watch(
  [activeSite, () => store.hydrated],
  async ([id, hydrated]) => {
    if (!id || id !== props.baseId || !hydrated || getFarmDraft(id) || busy.value) return
    try {
      await saveFarmDraft(id, seedDraft(store), undefined)
    } catch (e) {
      if (mounted && activeSite.value === id)
        msg.value = e instanceof Error ? e.message : '未能载入示例 DB。'
    }
  },
  { immediate: true },
)
function chooseCurrent(expected: string, next: FarmDraft, source: string) {
  if (!mounted || activeSite.value !== expected) throw Error('当前风场已切换。')
  const selection = reconcileDatabaseFarm(next.farms ?? [], expected)
  replaceOpenDatabase({ ...next, origin: { label: source } })
  activeSite.value = selection
}
async function importDatabase(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  const target = activeSite.value
  if (!file || importing.value || busy.value) return
  importError.value = ''
  importing.value = true
  const record = auditAttempt('导入 DB', target || '当前 DB', '修改')
  try {
    if (!file.size || file.size > 1024 * 1024) throw Error('请选择不超过 1 MiB 的 SQLite 文件。')
    const imported = await inspectFarmDatabase(target, await file.arrayBuffer())
    if (!mounted || activeSite.value !== target) return
    if (database.value && database.value.hash !== imported.database.hash) {
      try {
        await ElMessageBox.confirm(
          '上传的 SQLite 将完整替换当前 DB；不会推送或通知模块。如果新库没有当前风场，需要重新选择。如需保留现有 DB，请先导出。',
          '确认整库替换',
          { type: 'warning', confirmButtonText: '替换', cancelButtonText: '取消' },
        )
      } catch {
        return
      }
    }
    chooseCurrent(target, imported.database, '上传 SQLite')
    record('成功')
    ElMessage.success('当前 DB 已整库替换，未推送。')
  } catch (e) {
    if (!mounted || activeSite.value !== target) return
    record('失败')
    importError.value = e instanceof Error ? e.message : '导入失败'
  } finally {
    importing.value = false
  }
}
async function run(action: (id: string) => Promise<void> | void) {
  const id = activeSite.value
  if (!farm.value || busy.value || importing.value) return
  busy.value = true
  msg.value = ''
  try {
    await action(id)
  } catch (e) {
    if (mounted && activeSite.value === id)
      msg.value = e instanceof Error ? e.message : '操作未完成。'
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
    const availableTargets = await refreshOnline(id)
    let version = serviceVersion(id)
    if (!version && id === props.baseId && store.hydrated) {
      const original = await buildFarmDatabase(id, seedDraft(store))
      await refreshOnline(id)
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
function downloadCurrent() {
  if (database.value)
    download(
      bytesOf(database.value),
      (activeSite.value || 'wind-hub') + '-current',
      activeSite.value || '当前 DB',
    )
}
</script>

<template>
  <WorkbenchPanel compact title="风场与配置库">
    <el-form label-position="top" @submit.prevent>
      <el-form-item label="当前风场">
        <el-select
          v-model="activeSite"
          class="farm-selector"
          aria-label="当前风场"
          :disabled="!farms.length || importing || busy"
          placeholder="请选择风场"
        >
          <el-option v-for="item in farms" :key="item.id" :label="item.name" :value="item.id" />
        </el-select>
      </el-form-item>
    </el-form>
    <p v-if="openDatabase() && !activeSite" class="app-caption" role="status">
      {{
        farms.length ? '请选择新 DB 中的风场。选定前不可推送或通知模块。' : '新 DB 没有可用风场。'
      }}
    </p>
    <div class="db-summary">
      <span class="app-caption">DB Hash</span>
      <span class="app-mono db-hash">{{ database?.hash ?? '—' }}</span>
      <el-tag
        v-if="database && activeSite"
        size="small"
        effect="plain"
        :type="pendingPush ? 'warning' : 'success'"
        >{{ pendingPush ? '未推送' : '已推送' }}</el-tag
      >
    </div>
    <div class="app-actions db-actions">
      <el-button :disabled="busy" :loading="importing" @click="input?.click()">导入 DB</el-button>
      <el-button
        :disabled="!farm || !configService.ready || busy || syncing || importing"
        @click="pull"
        >从 Config Service 加载 DB</el-button
      >
      <el-button :disabled="!database || busy || importing" @click="downloadCurrent"
        >导出 DB</el-button
      >
      <el-button
        type="primary"
        plain
        :disabled="!farm || !pendingPush || !configService.ready || busy || syncing || importing"
        @click="push"
        >推送到 Config Service</el-button
      >
      <el-button
        :disabled="
          !farm ||
          !pushed ||
          pendingPush ||
          !targets.length ||
          (versionState.notifications?.versionId === pushed.id && confirmed === targets.length) ||
          !configService.ready ||
          busy ||
          syncing ||
          importing
        "
        @click="notify"
        >通知模块</el-button
      >
    </div>
    <input
      ref="input"
      hidden
      type="file"
      accept=".sqlite,.sqlite3,.db"
      aria-label="选择 SQLite 配置库"
      @change="importDatabase"
    />
    <p v-if="farm && !configService.ready" class="app-caption">
      {{ syncing ? '正在检查 Config Service' : configService.reason }}
    </p>
    <el-alert
      v-if="msg || importError"
      :title="msg || importError"
      type="warning"
      :closable="false"
      show-icon
    />
    <template v-if="activeSite">
      <el-divider />
      <h3 class="app-panel-title">模块当前 Hash</h3>
      <p v-if="pushed" class="app-caption">
        {{ publishState }} · {{ confirmed }}/{{ targets.length }} 个模块已确认
      </p>
      <el-table :data="targetStatuses" size="small" empty-text="当前风场没有可通知的已部署业务模块">
        <el-table-column prop="module" label="业务模块" min-width="132" />
        <el-table-column prop="host" label="宿主机" min-width="100" />
        <el-table-column label="最后确认的 DB Hash" min-width="230" show-overflow-tooltip>
          <template #default="{ row }"
            ><span class="app-mono">{{ row.loaded }}</span></template
          >
        </el-table-column>
        <el-table-column prop="status" label="加载结果" min-width="146" />
      </el-table>
    </template>
  </WorkbenchPanel>
</template>

<style scoped>
.farm-selector {
  width: var(--app-field-width-lg);
  max-width: 100%;
}
.db-hash {
  overflow-wrap: anywhere;
}
.db-summary {
  display: flex;
  gap: var(--app-space-2);
  flex-wrap: wrap;
  align-items: center;
}
.db-actions {
  margin-block: var(--app-space-3);
  flex-wrap: wrap;
}
</style>
