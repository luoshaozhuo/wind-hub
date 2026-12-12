<script setup lang="ts">
import { computed, ref } from 'vue'
import { Download, Plus, Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { databaseCheck, type ProjectDatabase } from '../../mocks/projectDatabase'
import {
  canAdd,
  definitions,
  pendingService,
  exportCompose,
  hostStatus,
  images,
  parseCompose,
  roles,
  type Compose,
  type Node,
  type Role,
} from '../../domain/composeDeployment'
import type { Overview, Selection } from '../../domain/overview'
import { EMPTY, formatTimestamp } from '../../utils/format'

const props = defineProps<{
  database?: ProjectDatabase
  plan: Compose
  data: Overview
  refreshedAt: number
  refreshFailed: boolean
  addInstance: (hostname: string, address: string, role: Role) => Promise<void>
}>()
const emit = defineEmits<{
  save: [value: Compose, action: string, target: string]
  select: [value: Selection]
}>()
const result = computed(() => databaseCheck(props.database, props.plan.baseline))
const upload = ref<HTMLInputElement>()
const uploading = ref(false)
const notice = ref('')
const moduleHost = ref('')
const moduleOpen = ref(false)
const moduleRole = ref<Role>()
const moduleError = ref('')
const addingModule = ref(false)
const options = computed(() =>
  roles.map(([id, label]) => ({
    id,
    label,
    available:
      !!pendingService(props.plan, props.data.units, moduleHost.value, id) ||
      canAdd(props.plan, moduleHost.value, id),
  })),
)
const hosts = {
  ready: { text: 'READY', tone: 'success', hint: undefined },
  ssh: { text: 'SSH 不可用', tone: 'warning', hint: '仅远程控制受限' },
  engine: { text: '引擎不可用', tone: 'warning', hint: '容器引擎未安装或不可访问；仅远程控制受限' },
  offline: { text: '断开', tone: 'danger', hint: undefined },
} as const
const tone = (node: Node) => hosts[hostStatus(node)]
const resourceLabels = [
  ['cpu', 'CPU'],
  ['memory', '内存'],
  ['disk', '磁盘'],
] as const
const resourceByHost = computed(
  () => new Map(props.data.hosts.map((host) => [host.id, host.resources])),
)
const resources = (node: Node) => resourceByHost.value.get(node.hostname)
const stale = (node: Node) => props.refreshFailed || hostStatus(node) === 'offline'
const mbps = (value: number | undefined) => (value === undefined ? EMPTY : value.toFixed(1))

const units = computed(() => new Map(props.data.units.map((u) => [u.hostId + '/' + u.hostname, u])))
const metadata = (node: Node, service: string) => units.value.get(node.hostname + '/' + service)
const sampleState = (node: Node, service: string) => {
  const runtime = metadata(node, service)?.runtime
  return runtime === 'running'
    ? '运行中'
    : runtime === 'unknown' || !runtime
      ? '状态未知'
      : '未运行'
}
function editBaseline(value: string) {
  emit('save', { ...props.plan, baseline: value }, '选择基准镜像', 'Compose')
}
async function readFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || uploading.value) return
  uploading.value = true
  notice.value = ''
  try {
    if (file.size > 262144) throw Error('文件超过 256 KiB。')
    const plan = parseCompose(await file.text(), props.plan.nodes)
    if (
      plan.nodes.some(
        (node) =>
          !props.plan.nodes.some(
            (item) => item.hostname === node.hostname && item.address === node.address,
          ),
      )
    ) {
      throw Error('Compose 含未登记的服务器，请先到实例配置登记后重试。')
    }
    const nodes = props.plan.nodes.map(
      (node) =>
        plan.nodes.find((item) => item.hostname === node.hostname) ?? { ...node, services: [] },
    )
    emit('save', { ...plan, nodes }, '导入 Compose', 'Compose')
    if (!plan.baseline)
      ElMessage.warning('未找到唯一匹配的样例镜像，请检查 Compose 或选择基准镜像。')
    else ElMessage.success('已导入 Compose 并匹配基准镜像。未运行任何服务。')
  } catch (error) {
    notice.value = error instanceof Error ? error.message : '导入失败。'
  } finally {
    uploading.value = false
  }
}
function download() {
  try {
    const url = URL.createObjectURL(
      new Blob([exportCompose(props.plan)], { type: 'text/yaml;charset=utf-8' }),
    )
    const a = document.createElement('a')
    a.href = url
    a.download = 'compose.yaml'
    a.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (error) {
    notice.value = error instanceof Error ? error.message : '导出失败。'
  }
}
function openModule(node: Node) {
  moduleHost.value = node.hostname
  moduleRole.value = undefined
  moduleError.value = ''
  moduleOpen.value = true
}
async function confirmModule() {
  const role = moduleRole.value
  const node = props.plan.nodes.find((node) => node.hostname === moduleHost.value)
  if (!role || !node || addingModule.value) return
  addingModule.value = true
  moduleError.value = ''
  try {
    await props.addInstance(node.hostname, node.address, role)
    moduleOpen.value = false
  } catch (error) {
    moduleError.value = error instanceof Error ? error.message : '无法添加并安装模块。'
  } finally {
    addingModule.value = false
  }
}
function selectUnit(host: Node, service: string) {
  const unit = metadata(host, service)
  if (unit) emit('select', { kind: 'unit', id: unit.id })
}
</script>

<template>
  <div class="workbench-stack compose-deployment">
    <div class="compose-toolbar">
      <div class="compose-toolbar-group">
        <el-select model-value="single" aria-label="部署模式" class="compose-mode">
          <el-option label="单实例部署" value="single" />
        </el-select>
        <div class="compose-toolbar-group" role="group" aria-label="基准镜像校核">
          <label for="compose-baseline" class="app-body">基准镜像</label>
          <el-select
            id="compose-baseline"
            :model-value="plan.baseline"
            aria-label="基准镜像"
            placeholder="选择样例镜像"
            class="compose-baseline"
            @change="editBaseline"
          >
            <el-option v-for="img in images" :key="img" :label="img" :value="img" />
          </el-select>
          <span class="app-caption">DB Hash</span>
          <el-tag :type="result.tone" effect="plain">{{ result.label }}</el-tag>
        </div>
      </div>
      <div class="compose-toolbar-group">
        <input
          ref="upload"
          type="file"
          accept=".yaml,.yml"
          aria-label="选择 Compose 文件"
          hidden
          @change="readFile"
        />
        <el-button :icon="Upload" :loading="uploading" @click="upload?.click()"
          >上传 Compose</el-button
        >
        <el-button
          :icon="Download"
          :disabled="!Object.keys(definitions(plan)).length"
          @click="download"
          >导出 Compose</el-button
        >
      </div>
    </div>

    <el-alert v-if="notice" :title="notice" type="warning" show-icon :closable="false" />
    <div class="compose-legend">
      <div class="compose-toolbar-group">
        <span class="app-caption"><i class="compose-dot is-success"></i>运行中</span>
        <span class="app-caption"><i class="compose-dot is-idle"></i>未运行</span>
        <span class="app-caption"><i class="compose-dot is-unknown"></i>状态未知</span>
      </div>
      <time class="app-caption app-mono" aria-label="刷新时间"
        >刷新时间 {{ refreshedAt ? formatTimestamp(new Date(refreshedAt)) : '—' }}</time
      >
    </div>

    <div class="compose-host-grid">
      <el-card v-for="node in plan.nodes" :key="node.hostname" shadow="never" class="compose-host">
        <template #header>
          <div class="compose-host-header">
            <el-button
              text
              class="compose-host-name"
              :aria-label="'查看主机 ' + node.hostname"
              @click="emit('select', { kind: 'host', id: node.hostname })"
              >{{ node.hostname }}</el-button
            >
            <span class="app-caption" :title="tone(node).hint"
              ><i class="compose-dot" :class="'is-' + tone(node).tone"></i
              >{{ tone(node).text }}</span
            >
            <span class="app-caption app-mono compose-address">{{ node.address }}</span>
          </div>
        </template>
        <section
          class="compose-resources"
          :class="{ 'is-stale': stale(node) }"
          :aria-label="node.hostname + ' 资源指标'"
        >
          <div class="compose-resource-gauges">
            <div v-for="[key, label] in resourceLabels" :key="key" class="compose-resource">
              <el-progress
                v-if="resources(node)"
                type="dashboard"
                :width="54"
                :stroke-width="4"
                :percentage="resources(node)![key]"
                :color="stale(node) ? 'var(--el-color-info)' : undefined"
                :aria-label="label"
              >
                <span class="app-caption app-mono">{{ resources(node)![key] }}%</span>
              </el-progress>
              <span v-else class="compose-metric-empty app-mono">{{ EMPTY }}</span>
              <span class="app-caption">{{ label }}</span>
            </div>
          </div>
          <div class="compose-traffic app-caption">
            <span>网络</span>
            <span class="app-mono">接收 {{ mbps(resources(node)?.rxMbps) }}</span>
            <span class="app-mono">发送 {{ mbps(resources(node)?.txMbps) }}</span>
            <span v-if="resources(node)">Mbps</span>
          </div>
          <p v-if="!resources(node)" class="app-caption compose-sample-note">暂无采样</p>
          <p v-else-if="stale(node)" class="app-caption compose-sample-note">
            上次采样
            <time :datetime="resources(node)!.sampledAt">{{
              formatTimestamp(new Date(resources(node)!.sampledAt))
            }}</time>
          </p>
        </section>
        <div class="compose-module-stack">
          <el-button
            v-for="service in node.services.filter(
              (name) => metadata(node, name)?.runtime !== 'not-installed',
            )"
            :key="service"
            class="compose-module"
            :aria-label="
              '查看模块 ' +
              (metadata(node, service)?.title ?? service) +
              '，' +
              sampleState(node, service)
            "
            @click="selectUnit(node, service)"
          >
            <i
              class="compose-dot"
              :class="
                sampleState(node, service) === '运行中'
                  ? 'is-success'
                  : sampleState(node, service) === '未运行'
                    ? 'is-idle'
                    : 'is-unknown'
              "
            ></i>
            {{ metadata(node, service)?.title ?? service }}
          </el-button>
          <el-button
            class="compose-module compose-add"
            :icon="Plus"
            :aria-label="'为 ' + node.hostname + ' 添加模块'"
            :disabled="tone(node).text !== 'READY'"
            :title="tone(node).text === 'READY' ? undefined : '主机未就绪，不能添加模块'"
            @click="openModule(node)"
            >添加模块</el-button
          >
        </div>
      </el-card>
    </div>
    <el-empty
      v-if="!plan.nodes.length"
      description="当前风场没有部署服务器，请先到系统配置 → 实例配置登记。"
      :image-size="72"
    />
    <el-dialog
      v-model="moduleOpen"
      :close-on-click-modal="!addingModule"
      :close-on-press-escape="!addingModule"
      :show-close="!addingModule"
      append-to-body
      :title="'添加模块 · ' + moduleHost"
      width="min(28rem, 94vw)"
    >
      <el-form label-position="top" @submit.prevent="confirmModule">
        <el-form-item label="模块">
          <el-select v-model="moduleRole" aria-label="选择模块" placeholder="选择模块">
            <el-option
              v-for="option in options"
              :key="option.id"
              :value="option.id"
              :label="option.label"
              :disabled="!option.available"
            >
              {{ option.label }}<span v-if="!option.available" class="app-caption">（已分配）</span>
            </el-option>
          </el-select>
        </el-form-item>
        <p class="app-caption">
          wind-hub 同一角色只分配一次；中间件可以分配到不同主机。添加即安装，安装后保持停止。
        </p>
        <el-alert
          v-if="moduleError"
          :title="moduleError"
          type="warning"
          :closable="false"
          show-icon
        />
        <div class="compose-footer">
          <el-button @click="moduleOpen = false" :disabled="addingModule">取消</el-button
          ><el-button
            type="primary"
            native-type="submit"
            :disabled="!moduleRole"
            :loading="addingModule"
            >添加</el-button
          >
        </div>
      </el-form>
    </el-dialog>
  </div>
</template>

<style scoped>
.compose-toolbar,
.compose-legend,
.compose-host-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  min-width: 0;
}
.compose-toolbar {
  padding: var(--app-space-2);
  background: var(--app-bg-subtle);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
}
.compose-toolbar-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  min-width: 0;
}
.compose-toolbar-group .el-button,
.compose-module-stack .el-button {
  margin: 0;
}
.compose-mode {
  width: var(--app-field-width-sm);
}
.compose-baseline {
  width: var(--app-field-width-md);
}
.compose-host-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: var(--app-space-3);
  align-items: start;
}
@media (min-width: 850px) {
  .compose-host-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (min-width: 1200px) {
  .compose-host-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
.compose-host :deep(.el-card__header),
.compose-host :deep(.el-card__body) {
  padding: var(--app-space-2) var(--app-space-3);
}
.compose-host :deep(.el-card__header) {
  background: var(--app-bg-subtle);
}
.compose-host-name.el-button {
  padding: 0;
  height: auto;
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-medium);
}
.compose-address {
  margin-inline-start: auto;
  white-space: nowrap;
}
.compose-resources {
  display: grid;
  gap: var(--app-space-2);
  padding: var(--app-space-2);
  margin-block-end: var(--app-space-2);
  background: var(--app-bg-subtle);
  border-radius: var(--app-panel-radius);
}
.compose-resources.is-stale {
  color: var(--el-text-color-secondary);
}
.compose-resource-gauges {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  text-align: center;
}
.compose-resource {
  display: grid;
  justify-items: center;
  gap: var(--app-space-1);
}
.compose-metric-empty {
  display: grid;
  place-items: center;
  min-height: 54px;
  color: var(--el-text-color-secondary);
}
.compose-traffic {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  padding-block-start: var(--app-space-2);
  border-block-start: 1px solid var(--app-border);
}
.compose-sample-note {
  margin: 0;
}
.compose-module-stack {
  display: grid;
  gap: var(--app-space-1);
}
.compose-module.el-button {
  display: flex;
  justify-content: flex-start;
  min-width: 0;
  height: auto;
  min-height: var(--el-component-size-small);
  padding: var(--app-space-1) var(--app-space-2);
}
.compose-dot {
  display: inline-block;
  vertical-align: middle;
  width: var(--app-space-2);
  height: var(--app-space-2);
  border-radius: 50%;
  margin-inline-end: var(--app-space-1);
  background: var(--el-color-info);
}
.compose-dot.is-success {
  background: var(--el-color-success);
}
.compose-dot.is-warning {
  background: var(--el-color-warning);
}
.compose-dot.is-danger {
  background: var(--el-color-danger);
}
.compose-dot.is-unknown {
  background: transparent;
  border: 1px solid var(--el-color-info);
}
.compose-add {
  border-style: dashed;
}
.compose-footer {
  display: flex;
  justify-content: flex-end;
  gap: var(--app-space-2);
  margin-top: var(--app-space-3);
}
.compose-footer .el-button {
  margin: 0;
}
</style>
