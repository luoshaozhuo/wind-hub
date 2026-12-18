<script setup lang="ts">
import { computed, ref } from 'vue'
import { feedback } from '../composables/feedback'
import { confirmAction } from '../composables/useEditGuard'
import { useQuery } from '@tanstack/vue-query'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { projectConfigApi } from '../api/projectConfig'
import type { ConfigModuleState, ConfigUpdateResult } from '../domain/projectConfig'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchStatus from '../components/workbench/WorkbenchStatus.vue'

const auditAttempt = useAuditAttempt()
const props = defineProps<{ siteId: string; siteName: string }>()
const status = useQuery({
  queryKey: ['project-configuration', props.siteId, 'status'],
  queryFn: ({ signal }) => projectConfigApi.status(props.siteId, signal),
  enabled: Boolean(props.siteId),
  refetchInterval: 5000,
  retry: false,
  gcTime: 0,
})
const snapshot = computed(() => status.data.value)
const connected = computed(() => Boolean(snapshot.value?.connected && !status.isError.value))
const hash = computed(() => (connected.value ? snapshot.value?.configHash : null))
const busy = ref<'upload' | 'backup' | 'notify' | null>(null)
const fileInput = ref<HTMLInputElement>()
const notification = ref<ConfigUpdateResult[] | null>(null)
const resultCounts = computed(() => ({
  updated: notification.value?.filter((row) => row.result === 'updated').length ?? 0,
  current: notification.value?.filter((row) => row.result === 'current').length ?? 0,
  skipped: notification.value?.filter((row) => row.result === 'skipped').length ?? 0,
}))
const canOperate = computed(() => Boolean(hash.value && !busy.value))

function comparison(row: ConfigModuleState) {
  if (!row.configHash || !hash.value) return { label: '未确认', tone: 'info' } as const
  return row.configHash === hash.value
    ? ({ label: '已一致', tone: 'success' } as const)
    : ({ label: '待更新', tone: 'warning' } as const)
}
function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : '请求失败。'
}
async function download() {
  const current = hash.value
  if (!current || !canOperate.value) return
  busy.value = 'backup'
  const record = auditAttempt('下载配置备份', props.siteId, '下载')
  try {
    const blob = await projectConfigApi.backup(props.siteId, current)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'wind-hub-mock-' + current.slice(0, 12) + '.sqlite3'
    document.body.append(link)
    link.click()
    record('成功')
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (error) {
    record('失败')
    feedback.error(errorMessage(error))
    void status.refetch()
  } finally {
    busy.value = null
  }
}
async function upload(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  const current = hash.value
  if (!file || !current || !canOperate.value) return
  if (file.size > 1024 * 1024) {
    feedback.warning('仅接受本预览生成的小型 SQLite 示例备份。')
    return
  }
  busy.value = 'upload'
  const record = auditAttempt('恢复配置库', props.siteId, '修改')
  try {
    try {
      await confirmAction(
        `风场：${props.siteName}。当前配置 Hash：${current}。上传 ${file.name} 只恢复 Mock 配置库，不通知模块重载；请勿上传正式数据库。`,
        '确认上传配置库',
        { type: 'warning', confirmButtonText: '确认上传', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    if (hash.value !== current) {
      feedback.warning('配置服务状态或 Hash 已变化，请核对后再试。')
      return
    }
    await projectConfigApi.upload(props.siteId, current, file)
    record('成功')
    notification.value = null
    await status.refetch()
    feedback.success('Mock 配置库已恢复，未通知模块更新。')
  } catch (error) {
    record('待核对')
    feedback.error(errorMessage(error))
    void status.refetch()
  } finally {
    busy.value = null
  }
}
async function notify() {
  const current = hash.value
  if (!current || !canOperate.value) return
  busy.value = 'notify'
  const record = auditAttempt('通知模块更新', props.siteId)
  try {
    try {
      await confirmAction(
        `通知 ${props.siteName} 的全部业务模块加载配置 Hash ${current}？未运行或通信异常的模块会标明未更新；本操作不会启动模块。`,
        '确认通知所有模块',
        { type: 'warning', confirmButtonText: '通知更新', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    if (hash.value !== current) {
      feedback.warning('配置服务状态或 Hash 已变化，请核对后再试。')
      return
    }
    notification.value = await projectConfigApi.notify(props.siteId, current)
    record(notification.value.some((row) => row.result === 'skipped') ? '部分完成' : '成功')
    await status.refetch()
  } catch (error) {
    record('待核对')
    feedback.error(errorMessage(error))
    void status.refetch()
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <el-empty v-if="!siteId" description="请选择已配置的风场" :image-size="60" />
  <div v-else class="configuration-update">
    <WorkbenchPanel
      compact
      title="配置服务"
      description="状态取自配置服务接口，与宿主机管理通信状态分开。"
    >
      <template #actions>
        <el-tag
          :type="connected ? 'success' : status.isPending.value ? 'info' : 'danger'"
          size="small"
        >
          {{ connected ? '连接正常' : status.isPending.value ? '正在连接' : '连接异常' }}
        </el-tag>
      </template>
      <div class="configuration-readings">
        <div>
          <span class="app-caption">服务版本</span
          ><strong class="app-body">{{
            connected ? (snapshot?.softwareVersion ?? '—') : '—'
          }}</strong>
        </div>
        <div>
          <span class="app-caption">数据库版本</span
          ><strong class="app-body">{{
            connected ? (snapshot?.databaseVersion ?? '—') : '—'
          }}</strong>
        </div>
        <div>
          <span class="app-caption">当前配置 Hash</span><code>{{ hash ?? '—' }}</code>
        </div>
      </div>
      <el-alert
        v-if="!connected && !status.isPending.value"
        class="app-mt-3"
        type="warning"
        :closable="false"
        title="配置服务连接异常，上传、备份下载和通知更新均不可用。"
      />
      <p class="app-caption app-mt-3">
        Mock 只接受本页生成的 SQLite 示例备份。上传恢复后不会自动通知模块。
      </p>
      <div class="configuration-actions app-actions">
        <input ref="fileInput" type="file" accept=".sqlite3,.sqlite,.db" hidden @change="upload" />
        <el-button :disabled="!canOperate" :loading="busy === 'upload'" @click="fileInput?.click()"
          >上传配置库</el-button
        >
        <el-button :disabled="!canOperate" :loading="busy === 'backup'" @click="download"
          >备份下载</el-button
        >
        <el-button
          type="primary"
          class="app-primary-action"
          :disabled="!canOperate"
          :loading="busy === 'notify'"
          @click="notify"
          >通知所有模块更新</el-button
        >
      </div>
    </WorkbenchPanel>

    <WorkbenchPanel
      compact
      title="模块生效配置"
      description="逐个比较当前配置与模块已生效的 Hash；通信异常时不把上次值当成当前值。"
    >
      <el-table
        :data="snapshot?.modules ?? []"
        size="small"
        row-key="id"
        :empty-text="status.isPending.value ? '正在获取模块状态' : '暂无可用的模块状态'"
      >
        <el-table-column label="模块" prop="name" min-width="162" />
        <el-table-column label="宿主机" prop="host" min-width="95" />
        <el-table-column label="运行状态" min-width="100">
          <template #default="{ row }"><WorkbenchStatus :state="row.state" /></template>
        </el-table-column>
        <el-table-column label="当前生效的配置 Hash" min-width="190">
          <template #default="{ row }">
            <code class="config-hash">{{ connected ? (row.configHash ?? '—') : '—' }}</code>
            <div
              v-if="(!row.configHash && row.lastKnownHash) || (!connected && row.configHash)"
              class="app-caption config-hash"
            >
              最后已知：{{ row.configHash ?? row.lastKnownHash }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="一致性" min-width="95">
          <template #default="{ row }"
            ><el-tag :type="comparison(row).tone" size="small">{{
              comparison(row).label
            }}</el-tag></template
          >
        </el-table-column>
      </el-table>
    </WorkbenchPanel>
    <WorkbenchPanel v-if="notification" compact title="本次通知结果">
      <p class="app-body">
        已更新 {{ resultCounts.updated }} · 已一致 {{ resultCounts.current }} · 未更新
        {{ resultCounts.skipped }}
      </p>
      <el-table :data="notification" size="small" row-key="id">
        <el-table-column label="模块" prop="name" min-width="140" />
        <el-table-column label="结果" min-width="98">
          <template #default="{ row }">
            <el-tag :type="row.result === 'skipped' ? 'warning' : 'success'" size="small">
              {{
                row.result === 'updated' ? '已更新' : row.result === 'current' ? '已一致' : '未更新'
              }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="说明" prop="detail" min-width="140" />
      </el-table>
    </WorkbenchPanel>
  </div>
</template>

<style scoped>
.configuration-update {
  display: grid;
  gap: var(--app-card-gap);
  min-width: 0;
}
.configuration-readings {
  display: grid;
  grid-template-columns: minmax(0, 0.75fr) minmax(0, 0.75fr) minmax(0, 2fr);
  gap: var(--app-space-3);
  padding: var(--app-space-3);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.configuration-readings > div {
  min-width: 0;
  display: grid;
  gap: var(--app-space-1);
  align-content: start;
}
.configuration-readings code,
.config-hash {
  overflow-wrap: anywhere;
}
.configuration-actions {
  flex-wrap: wrap;
  margin-top: var(--app-space-3);
}
.configuration-actions .el-button {
  margin: 0;
}
@media (max-width: 767px) {
  .configuration-readings {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .configuration-readings > :last-child {
    grid-column: 1/-1;
  }
}
</style>
