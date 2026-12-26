<script setup lang="ts">
import { validateForExport } from '../native-config/database'
import ConfigurationHint from '../components/workbench/ConfigurationHint.vue'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { feedback } from '../composables/feedback'
import { confirmAction } from '../composables/useEditGuard'
import { Bell, Download, Plus, Promotion, RefreshRight, Upload } from '@element-plus/icons-vue'
import type { WindFarmOption } from '../domain/projectConfig'
import { normalizeFarmId, validFarmId } from '../domain/projectConfig'
import { backupDatabase, stageDatabase, checkImport, type RollbackSource } from '../api/project'
import {
  nativeDraft,
  nativeError,
  nativeReady,
  nativeMode,
  replaceWorkingDatabase,
  requestFarmCreation,
  workingDatabase,
} from '../native-config/store'
import { publicationStatus, preparePublication } from '../api/publication'
import { OVERVIEW_REFRESH_MS } from '../domain/overview'
import type { Publication } from '../api/deployment'
import { useAuditAttempt } from '../composables/useAuditAttempt'

import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[] }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const native = computed(() => (nativeMode.value ? nativeDraft.value : undefined))
const database = workingDatabase
const currentEditable = computed(() => native.value?.version === 'wind-hub')
const sourceSite = ref('')
const sourceHash = ref('')
const context = ref<Publication>()
const pushed = computed(() =>
  context.value?.pushedId ? { id: context.value.pushedId } : undefined,
)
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
  feedback.error(e instanceof Error ? e.message : fallback)
}
function openCreateFarm() {
  sourceSite.value = activeSite.value
  sourceHash.value = native.value?.hash ?? ''
  Object.assign(newFarm, {
    name: '',
    id: '',
    basis: sourceSite.value ? 'current' : 'blank',
  })
  creatingFarm.value = true
}
async function confirmReplacement(title: string, message: string) {
  try {
    await confirmAction(message, title, {
      type: 'warning',
      confirmButtonText: '替换工作库',
      cancelButtonText: '取消',
    })
    return true
  } catch {
    return false
  }
}
async function createFarm() {
  if (savingFarm.value || !nativeReady.value) return
  savingFarm.value = true
  const id = normalizeFarmId(newFarm.id)
  const name = newFarm.name.trim()
  const previous = native.value
  const source = sourceSite.value
  const basis = newFarm.basis
  try {
    if (!validFarmId(id) || !name || name.length > 80) throw Error('请填写有效的风场名称和 ID。')
    if (!previous || previous.hash !== sourceHash.value || source !== activeSite.value)
      throw Error('工作库或当前风场已变化，请重新打开新增窗口。')
    await requestFarmCreation(
      { id, name, basis, source: basis === 'current' ? source : '' },
      previous.hash,
    )
    auditAttempt('新增风场', id, '修改')('成功')
    creatingFarm.value = false
    feedback.success('已新增风场，默认停用。')
  } catch (e) {
    reportError(e, '新增风场未完成。')
  } finally {
    savingFarm.value = false
  }
}

const configService = computed(
  () => context.value?.service ?? { ready: false, reason: '尚未确认服务状态' },
)
const targets = computed(() => context.value?.targets ?? [])
const businessStatuses = targets
const targetStatuses = computed(() => [...(context.value?.configs ?? []), ...targets.value])
const confirmed = computed(() => businessStatuses.value.filter((target) => target.matches).length)
const publishState = computed(() => {
  if (!context.value) return '未取得部署状态'
  if (!pushed.value) return '尚无已推送版本'
  if (!targets.value.length) return '已推送，尚未部署业务模块'
  const evidence = `已发布版本：${confirmed.value}/${targets.value.length} 个业务模块确认`
  if (pendingPush.value) return '当前 DB 未推送 · ' + evidence
  if (confirmed.value < targets.value.length && context.value?.notifiedId !== pushed.value.id)
    return '已推送，待通知 · ' + evidence
  return evidence
})
let refreshSequence = 0
async function refreshService(id = activeSite.value, background = false) {
  if (!id || !mounted) return
  const sequence = ++refreshSequence
  if (!background) syncing.value = true
  try {
    const value = await publicationStatus(id, database.value?.hash ?? '')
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
  [activeSite, () => database.value?.hash],
  ([id]) => {
    context.value = undefined
    syncing.value = false
    void refreshService(id)
  },
  { immediate: true },
)
async function replaceDatabase(source: File | string | RollbackSource, target: string) {
  const rollback = typeof source === 'object' && 'publication_id' in source
  const base = database.value?.hash
  if (!base) throw Error('工作库摘要不可用。')
  const valid = () => mounted && activeSite.value === target && database.value?.hash === base
  const stage = await stageDatabase(base, source)
  if (!valid()) throw Error('风场或数据库已变化，请重新核对。')
  if (stage.candidate_digest === base) {
    feedback.success('候选库与当前工作库相同，无需替换。')
    return
  }
  const input = await checkImport(stage)
  const describe = (ids: string[]) =>
    ids.length + ' 个' + (ids.length ? '（' + ids.join('、') + '）' : '')
  if (
    !valid() ||
    !(await confirmReplacement(
      rollback ? '回退到发布前的工作库' : '确认整库替换',
      (rollback
        ? '发布记录 ' + source.publication_id + '，备份摘要 ' + stage.candidate_digest + '。'
        : '') +
        '候选版本 ' +
        stage.schema_version +
        '，' +
        stage.size_bytes +
        ' 字节。新增风场 ' +
        describe(stage.added) +
        '，移除风场 ' +
        describe(stage.removed) +
        '，保留风场 ' +
        describe(stage.retained) +
        '。替换仅影响工作库，不推送或通知模块。',
    ))
  )
    return
  if (!valid()) throw Error('风场或数据库已变化，未执行替换。')
  await replaceWorkingDatabase(input)
  feedback.success(
    rollback
      ? '工作库已回退并回读。请核对后推送，再通知模块加载。'
      : '工作库已替换并回读，未推送。',
  )
}
async function importDatabase(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  const target = activeSite.value
  if (!file || importing.value || busy.value || savingFarm.value || !nativeReady.value) return
  importing.value = true
  try {
    await replaceDatabase(file, target)
  } catch (e) {
    if (mounted) reportError(e, '导入失败。')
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
  if (!next?.service.ready)
    throw Error((next?.service.reason ?? '未能确认服务状态') + '，未执行线上操作。')
  return next
}
async function pull() {
  await run(async (id) => {
    const state = await refreshOnline(id)
    if (!state.pushedId) throw Error('配置服务尚无已确认版本。')
    await replaceDatabase(id, id)
  })
}
async function rollbackPublication() {
  await run(async (id) => {
    const state = await refreshOnline(id)
    if (
      !state.publication_id ||
      !state.rollback_digest ||
      state.base_digest !== database.value?.hash ||
      state.pushedId !== state.base_digest
    )
      throw Error('当前版本没有可回退的发布记录。')
    await replaceDatabase(
      { farm_id: id, publication_id: state.publication_id, rollback_digest: state.rollback_digest },
      id,
    )
  })
}
async function publish(reload: boolean) {
  await run(async (id) => {
    const hash = database.value?.hash
    if (!hash) return
    const state = await refreshOnline(id)
    if (state.base_digest !== hash || reload !== (state.pushedId === hash))
      throw Error('配置版本已变化，请重新核对。')
    const check = await preparePublication(state, reload)
    const valid = () => mounted && id === activeSite.value && hash === database.value?.hash
    if (!valid()) return
    try {
      await confirmAction(
        reload
          ? '通知 ' +
              id +
              ' 的 ' +
              state.targets.map((t) => t.module + '@' + t.host).join('、') +
              ' 加载版本 ' +
              hash +
              '。未确认的模块保留上次已知版本。'
          : '整库涉及风场 ' +
              check.farms.join('、') +
              '。正式版本 ' +
              (state.pushedId ?? '无') +
              ' 将更新为 ' +
              hash +
              '，不通知模块加载。',
        reload ? '通知模块加载' : '推送到 Config Service',
        {
          type: 'warning',
          confirmButtonText: reload ? '通知加载' : '确认推送',
          cancelButtonText: '取消',
        },
      )
    } catch {
      return
    }
    if (!valid()) throw Error('风场或工作库已变化，未执行操作。')
    const result = await check.submit()
    if (!valid()) return
    context.value = result
    const missing = reload ? result.targets.filter((t) => !t.matches).length : 0
    auditAttempt(
      reload ? '通知模块加载版本' : '推送 DB',
      id + ' / ' + hash,
      '修改',
    )(missing ? '失败' : '成功')
    if (missing) feedback.info('仍有 ' + missing + ' 个模块未确认加载，请核对实例状态。')
    else feedback.success(reload ? '目标模块已确认加载。' : 'DB 已推送，尚未通知模块。')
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
    const id = activeSite.value
    if (native.value) await validateForExport(native.value)
    const bytes = await backupDatabase(file.hash)
    if (!mounted || id !== activeSite.value || file.hash !== database.value?.hash)
      throw Error('工作库或风场已变化，请重新导出。')
    download(bytes, (id || 'wind-hub') + '-current', '当前 DB')
  } catch (e) {
    reportError(e, '导出失败。')
  } finally {
    busy.value = false
  }
}
const operating = computed(() => busy.value || syncing.value || importing.value)
const canPull = computed(
  () => !!database.value && !!farm.value && configService.value.ready && !operating.value,
)
const canPush = computed(() => canPull.value && pendingPush.value)
const canNotify = computed(
  () =>
    canPull.value &&
    !!pushed.value &&
    !pendingPush.value &&
    targets.value.length > 0 &&
    targets.value.some((target) => target.ready && !target.matches),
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
              v-if="database"
              :icon="Plus"
              :disabled="!nativeReady || operating || !currentEditable"
              :title="currentEditable ? undefined : '请先加载工作库'"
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
      {{ database ? '当前 DB 没有启用的风场，请先新增风场。' : '请先加载工作 DB。' }}
    </p>
    <div v-if="database" class="db-toolbar">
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
            >上传 DB</el-button
          >
          <el-button size="small" :icon="RefreshRight" :disabled="!canPull || !pushed" @click="pull"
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
            @click="publish(false)"
            >推送到 Config Service</el-button
          >
          <el-button
            size="small"
            :icon="Bell"
            :type="canNotify ? 'primary' : undefined"
            :disabled="!canNotify"
            @click="publish(true)"
            >通知模块</el-button
          >
          <el-button
            size="small"
            :disabled="!canPull || pendingPush || !context?.rollback_digest"
            @click="rollbackPublication"
            >回退工作库</el-button
          >
        </div>
      </div>
    </div>
    <el-alert v-if="nativeError && !database" :title="nativeError" type="error" :closable="false" />
    <input
      ref="input"
      hidden
      type="file"
      accept=".sqlite,.sqlite3,.db"
      aria-label="选择 SQLite 配置库"
      @change="importDatabase"
    />
    <ConfigurationHint
      v-if="farm && context && !configService.ready && !syncing"
      :message="configService.reason + '。请检查配置服务的部署和启动状态。'"
      to="deployment"
    />
    <p v-else-if="farm && !configService.ready" class="app-caption service-status">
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
      <el-form-item label="新建方式" required>
        <el-radio-group v-model="newFarm.basis" aria-label="新建方式">
          <el-radio value="current" :disabled="!sourceSite">基于当前风场</el-radio>
          <el-radio value="blank">完全新建</el-radio>
        </el-radio-group>
      </el-form-item>
      <p class="app-caption">
        {{
          sourceSite
            ? newFarm.basis === 'blank'
              ? '新风场不含设备分组、实例、服务和任务。'
              : '复制分组、设备、服务和任务，共用服务器和基础设施。复制的服务默认停用，请复核地址后启用。'
            : ''
        }}
        原风场不变。共用字典、设备型号和点表，不自动推送或部署。
      </p>
    </el-form>
    <template #footer>
      <el-button :disabled="savingFarm" @click="creatingFarm = false">取消</el-button>
      <el-button type="primary" :loading="savingFarm" @click="createFarm">创建</el-button>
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
  border-block-start: var(--app-line-thin) var(--el-border-color-lighter);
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
