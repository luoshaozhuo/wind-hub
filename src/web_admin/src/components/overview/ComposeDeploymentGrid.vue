<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Download, Plus, Upload } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { databaseCheck, type ProjectDatabase } from '../../mocks/projectDatabase'
import {
  failureSample,
  mockHostRegistration,
  type CheckResult,
} from '../../domain/hostRegistration'
import {
  canAdd,
  definitions,
  pendingService,
  exportCompose,
  hostStatus,
  images,
  nextMockHost,
  parseCompose,
  roles,
  type Compose,
  type Node,
  type Role,
} from '../../domain/composeDeployment'
import type { Overview, Selection } from '../../domain/overview'
import { formatTimestamp } from '../../utils/format'

const props = defineProps<{
  database?: ProjectDatabase
  plan: Compose
  data: Overview
  refreshedAt: number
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
const hostOpen = ref(false)
const hostname = ref('')
const ip = ref('')
const hostError = ref('')
const checking = ref(false)
const completed = ref(false)
type VisibleCheck = Omit<CheckResult, 'state'> & { state: CheckResult['state'] | 'pending' }
const checkRows = ref<VisibleCheck[]>([])
const stateLabels = { pass: '通过', fail: '失败', skip: '跳过', pending: '检查中' }
const stateTones = { pass: 'success', fail: 'danger', skip: 'info', pending: 'warning' } as const
let cancelled = false
onBeforeUnmount(() => {
  cancelled = true
})
watch([hostname, ip], () => {
  if (!checking.value) {
    checkRows.value = []
    hostError.value = ''
  }
})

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
    emit('save', plan, '导入 Compose', 'Compose')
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
function openHost() {
  const defaults = nextMockHost(props.plan.nodes)
  hostname.value = defaults.hostname
  ip.value = defaults.address
  hostError.value = ''
  checkRows.value = []
  completed.value = false
  hostOpen.value = true
}
async function addHost() {
  if (checking.value || completed.value) return
  const node = {
    hostname: hostname.value.trim().toLowerCase(),
    address: ip.value.trim(),
    services: [],
  }
  const checks = mockHostRegistration(node, props.plan.nodes)
  checking.value = true
  hostError.value = ''
  checkRows.value = []
  try {
    for (const step of checks) {
      if (step.state !== 'skip') {
        checkRows.value.push({ ...step, state: 'pending', detail: '正在模拟检查…' })
        await new Promise((resolve) => setTimeout(resolve, 330))
        if (cancelled) return
        checkRows.value.splice(-1, 1, step)
      } else {
        checkRows.value.push(step)
      }
    }
    const failure = checks.find(({ state }) => state === 'fail')
    if (failure) {
      hostError.value = '未添加：' + failure.label + ' · ' + failure.detail + '。'
      return
    }
    // The deployment plan can change while the dialog is open.
    if (mockHostRegistration(node, props.plan.nodes).some(({ state }) => state === 'fail')) {
      hostError.value = '未添加：部署清单已变化，请修改输入后重试。'
      return
    }
    emit('save', { ...props.plan, nodes: [...props.plan.nodes, node] }, '添加主机', node.hostname)
    completed.value = true
  } finally {
    if (!cancelled) checking.value = false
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
      <el-button class="compose-add compose-add-host" aria-label="添加主机" @click="openHost"
        ><span
          ><el-icon><Plus /></el-icon>添加主机</span
        ></el-button
      >
    </div>

    <el-dialog
      v-model="hostOpen"
      append-to-body
      title="添加主机"
      width="min(30rem, 94vw)"
      :close-on-click-modal="!checking"
      :close-on-press-escape="!checking"
      :show-close="!checking"
    >
      <el-form label-position="top" :disabled="checking || completed" @submit.prevent="addHost">
        <el-form-item label="主机名"
          ><el-input v-model="hostname" maxlength="63" placeholder="host-11"
        /></el-form-item>
        <el-form-item label="管理 IPv4"
          ><el-input v-model="ip" maxlength="15" placeholder="192.0.2.11"
        /></el-form-item>
      </el-form>
      <div class="app-actions">
        <span class="app-caption">Mock 检查，不发送网络请求。</span>
        <el-button link type="primary" :disabled="checking || completed" @click="ip = failureSample"
          >填入失败样例</el-button
        >
      </div>
      <section
        v-if="checkRows.length"
        aria-label="检查结果"
        aria-live="polite"
        class="host-check-results"
      >
        <ol>
          <li v-for="row in checkRows" :key="row.label">
            <span class="check-label">{{ row.label }}</span>
            <el-tag :type="stateTones[row.state]" size="small" effect="plain">{{
              stateLabels[row.state]
            }}</el-tag>
            <span class="app-caption">{{ row.detail }}</span>
          </li>
        </ol>
        <el-alert v-if="hostError" :title="hostError" type="error" :closable="false" show-icon />
        <el-alert
          v-else-if="completed"
          title="检查通过，主机已添加。"
          type="success"
          :closable="false"
          show-icon
        />
      </section>
      <template #footer>
        <el-button v-if="completed" type="primary" @click="hostOpen = false">完成</el-button>
        <template v-else>
          <el-button :disabled="checking" @click="hostOpen = false">取消</el-button>
          <el-button type="primary" :loading="checking" @click="addHost">{{
            checking ? '检查中' : '检查并添加'
          }}</el-button>
        </template>
      </template>
    </el-dialog>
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
  grid-template-columns: repeat(
    auto-fit,
    minmax(min(100%, calc(var(--app-field-width-md) + var(--app-space-4))), 1fr)
  );
  gap: var(--app-space-3);
  align-items: stretch;
}
@media (min-width: 1320px) {
  .compose-host-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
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
.compose-add-host.el-button {
  height: auto;
  min-height: calc(var(--el-component-size) * 3);
  min-width: 0;
  width: 100%;
  margin: 0;
}
.compose-add-host span {
  display: grid;
  justify-items: center;
  gap: var(--app-space-2);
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
.host-check-results {
  margin-top: var(--app-space-3);
}
.host-check-results ol {
  list-style: none;
  margin: 0 0 var(--app-space-2);
  padding: 0;
}
.host-check-results li {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  padding: var(--app-space-1) 0;
}
.check-label {
  min-width: max-content;
}
</style>
