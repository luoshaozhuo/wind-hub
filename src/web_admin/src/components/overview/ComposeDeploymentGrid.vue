<script setup lang="ts">
import { computed, ref } from 'vue'
import { Download, Plus, Upload } from '@element-plus/icons-vue'
import { feedback } from '../../composables/feedback'

import ConfigurationHint from '../workbench/ConfigurationHint.vue'
import LaunchOptions from './LaunchOptions.vue'
import { nativeDraft } from '../../native-config/store'
import InfrastructureEditor from '../configuration/InfrastructureEditor.vue'
import DeploymentServerInstances from '../configuration/DeploymentServerInstances.vue'
import { confirmAction } from '../../composables/useEditGuard'
import { kinds } from '../../native-config/inventory'
import type { DeploymentSnapshot } from '../../api/deployment'
import {
  canAdd,
  definitions,
  addModule,
  removeModule,
  roleOf,
  isModuleRole,
  exportCompose,
  parseCompose,
  roles,
  repeatable,
  type Compose,
  type Node,
  type Role,
} from '../../domain/composeDeployment'
import type { Selection } from '../../domain/overview'
import { EMPTY, formatTimestamp } from '../../utils/format'
import TurbinePlotOptions from '../workbench/TurbinePlotOptions.vue'
import HostResourceRings from './HostResourceRings.vue'

const props = defineProps<{
  farm: string
  databaseHash?: string
  save: (value: Compose, action: string, target: string) => Promise<void>
  plan: Compose
  data: DeploymentSnapshot
  refreshedAt: number
  refreshFailed: boolean
  addInstance: (hostname: string, address: string, role: Role, instance?: string) => Promise<void>
}>()
const emit = defineEmits<{
  refresh: []
  select: [value: Selection]
}>()
const hostStatus = (node: Node) => props.data.checks[node.hostname]?.status ?? 'offline'
const hostColumns = ref(3)
const upload = ref<HTMLInputElement>()
const uploading = ref(false)
const notice = ref('')
const moduleHost = ref('')
const moduleOpen = ref(false)
const moduleRole = ref<Role>()
const editor = ref<'服务器' | '基础设施实例'>()
const hasInventory = computed(
  () =>
    nativeDraft.value?.version === '2.1.0' ||
    nativeDraft.value?.version === '2.3.0' ||
    nativeDraft.value?.version === '2.4.0' ||
    nativeDraft.value?.version === '2.5.0',
)
const deploying = ref(false)
const setting = ref<{ name: string; plan: Compose; source: string }>()
function configure(node: Node, name: string) {
  const target = pending.value.find((t) => t.node.hostname === node.hostname && t.name === name)
  if (!target) return
  try {
    const plan = node.services.includes(name)
      ? props.plan
      : addModule(props.plan, node.hostname, target.role, target.instance)
    setting.value = { name, plan, source: JSON.stringify(props.plan) }
  } catch (e) {
    feedback.error((e as Error).message)
  }
}
async function saveOptions(plan: Compose, action: string, name: string) {
  if (
    setting.value?.source !== JSON.stringify(props.plan) ||
    !pending.value.some((t) => t.name === name)
  )
    throw Error('计划或应用状态已变化，请重新打开。')
  await props.save(plan, action, name)
}

const external = computed(() => props.data.servers?.filter((s) => !s.managed) ?? [])
const serviceRows = (id: string) => props.data.servers?.find((s) => s.id === id)?.services ?? []
const tcpText = (tcp: boolean | null) =>
  props.refreshFailed || tcp === null ? 'TCP 未知' : tcp ? 'TCP 可达' : 'TCP 未通'
type Target = { node: Node; name: string; role: Role; instance?: string }
const pending = computed(() => {
  const result: Target[] = []
  for (const node of props.plan.nodes) {
    for (const name of node.services) {
      const role = roleOf(name, definitions(props.plan)[name]!)
      if (
        isModuleRole(role) &&
        metadata(node, name)?.runtime === 'not-installed' &&
        !serviceRows(node.hostname).some((i) => i.id === name)
      )
        result.push({ node, name, role, instance: name })
    }
    for (const service of serviceRows(node.hostname)) {
      const state = metadata(node, service.id)?.runtime
      if (service.managed && (!state || state === 'not-installed'))
        result.push({ node, name: service.id, role: service.kind, instance: service.id })
    }
  }
  return result.sort(
    (a, b) => Number(b.role === 'configuration') - Number(a.role === 'configuration'),
  )
})
async function deploy(targets: Target[]) {
  if (deploying.value || !targets.length || props.refreshFailed) return
  deploying.value = true
  try {
    try {
      await confirmAction(
        '部署 ' +
          targets.map((t) => t.node.hostname + ' / ' + t.name).join('、') +
          '？部署完成后需手动启动。',
        '确认部署',
        { confirmButtonText: '部署' },
      )
    } catch {
      return
    }
    const failed: string[] = []
    for (const t of targets) {
      try {
        if (
          props.refreshFailed ||
          hostStatus(t.node) !== 'ready' ||
          !pending.value.some(
            (x) =>
              x.node.hostname === t.node.hostname &&
              x.node.address === t.node.address &&
              x.name === t.name &&
              x.role === t.role,
          )
        )
          throw Error('主机未就绪或计划已变化')
        await props.addInstance(t.node.hostname, t.node.address, t.role, t.instance)
      } catch (e) {
        failed.push(t.name + ' · ' + (e instanceof Error ? e.message : '部署失败'))
      }
    }
    if (failed.length)
      feedback.error('成功 ' + (targets.length - failed.length) + ' 项，失败 ' + failed.join('、'))
    else feedback.success('已部署 ' + targets.length + ' 项，请在应用详情中启动。')
  } finally {
    deploying.value = false
    emit('refresh')
  }
}
const deployOne = (node: Node, name: string) =>
  deploy(pending.value.filter((t) => t.node.hostname === node.hostname && t.name === name))
async function cancelPlan(node: Node, name: string) {
  try {
    await confirmAction('从计划移除 ' + name + '？', '移除计划', { type: 'warning' })
  } catch {
    return
  }
  try {
    if (metadata(node, name)?.runtime !== 'not-installed') throw Error('应用状态已变化')
    await props.save(removeModule(props.plan, node.hostname, name), '移除计划', name)
  } catch (e) {
    feedback.error((e as Error).message)
  }
}
const moduleError = ref('')
const addingModule = ref(false)
const options = computed(() =>
  roles
    .filter(([id]) => !props.data.servers || !repeatable(id))
    .map(([id, label]) => ({
      id,
      label,
      available: canAdd(props.plan, moduleHost.value, id),
    })),
)
const hosts = {
  ready: { text: 'READY', tone: 'success', hint: undefined },
  ssh: { text: 'SSH 不可用', tone: 'warning', hint: '仅远程控制受限' },
  engine: { text: '引擎不可用', tone: 'warning', hint: '容器引擎未安装或不可访问；仅远程控制受限' },
  offline: { text: '断开', tone: 'danger', hint: undefined },
} as const
const tone = (node: Node) => hosts[hostStatus(node)]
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
      : '已停止'
}
function editBaseline(value: string) {
  void props
    .save({ ...props.plan, baseline: value }, '选择基准镜像', 'Compose')
    .catch((e) => feedback.error(e.message))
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
      throw Error('Compose 含未登记的服务器，请先在服务器管理中登记后重试。')
    }
    const nodes = props.plan.nodes.map(
      (node) =>
        plan.nodes.find((item) => item.hostname === node.hostname) ?? { ...node, services: [] },
    )
    await props.save({ ...plan, nodes }, '导入 Compose', 'Compose')
    if (!plan.baseline) feedback.warning('未找到唯一匹配的镜像，请检查 Compose 或选择基准镜像。')
    else feedback.success('已导入 Compose 并匹配基准镜像。未运行任何服务。')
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
    await props.save(addModule(props.plan, node.hostname, role), '添加部署计划', role)
    feedback.success('计划已保存，尚未部署。')
    moduleOpen.value = false
  } catch (error) {
    moduleError.value = error instanceof Error ? error.message : '无法保存计划。'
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
    <LaunchOptions
      v-if="setting"
      :plan="setting.plan"
      :name="setting.name"
      :save="saveOptions"
      @close="setting = undefined"
    />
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
            placeholder="选择镜像"
            class="compose-baseline"
            @change="editBaseline"
          >
            <el-option v-for="img in data.images" :key="img" :label="img" :value="img" />
          </el-select>
          <span class="app-caption">DB Hash</span>
          <el-tag :title="databaseHash" type="info" effect="plain">{{
            databaseHash?.slice(0, 12) ?? '未加载'
          }}</el-tag>
        </div>
      </div>
      <div class="compose-toolbar-group">
        <el-button @click="editor = '服务器'">服务器管理</el-button>
        <el-button v-if="hasInventory" @click="editor = '基础设施实例'">基础设施实例</el-button>
        <el-button
          type="primary"
          :disabled="!pending.length || refreshFailed"
          :loading="deploying"
          @click="deploy(pending)"
          >全部部署（{{ pending.length }}）</el-button
        >
        <TurbinePlotOptions v-model:columns="hostColumns" column-label="每行服务器数" />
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

    <el-drawer
      :model-value="!!editor"
      @close="editor = undefined"
      append-to-body
      destroy-on-close
      size="min(850px,100vw)"
      :title="editor"
    >
      <InfrastructureEditor
        v-if="editor && hasInventory"
        :key="farm + editor"
        :farm="farm"
        :services="editor === '基础设施实例'"
        @updated="emit('refresh')"
      />
      <DeploymentServerInstances
        v-else-if="editor"
        :site-id="farm"
        in-drawer
        @updated="emit('refresh')"
      />
    </el-drawer>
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

    <div class="compose-host-grid" :data-columns="hostColumns">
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
          <HostResourceRings :resources="resources(node)" :stale="stale(node)" />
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
          <div
            v-for="name in node.services.filter(
              (n) => !serviceRows(node.hostname).some((i) => i.id === n),
            )"
            :key="name"
            class="infra-line"
          >
            <strong>{{ metadata(node, name)?.title ?? name }}</strong>
            <template v-if="metadata(node, name)?.runtime === 'not-installed'">
              <span class="app-caption">计划</span>
              <el-button link :disabled="deploying || refreshFailed" @click="configure(node, name)"
                >启动选项</el-button
              >
              <el-button link :disabled="deploying || refreshFailed" @click="cancelPlan(node, name)"
                >移除</el-button
              >
              <el-button
                link
                type="primary"
                :disabled="deploying || refreshFailed || hostStatus(node) !== 'ready'"
                @click="deployOne(node, name)"
                >部署</el-button
              >
            </template>
            <el-button
              v-else
              link
              type="primary"
              :aria-label="'查看模块 ' + name"
              @click="selectUnit(node, name)"
              >{{ sampleState(node, name) }}</el-button
            >
          </div>
          <div
            v-for="service in serviceRows(node.hostname)"
            :key="'infra-' + service.id"
            class="infra-line"
          >
            <div>
              <strong>{{ kinds[service.kind] }} · {{ service.id }}</strong>
              <div class="app-caption">
                {{ service.host }}:{{ service.port }} · {{ tcpText(service.tcp) }} ·
                {{
                  service.managed
                    ? !metadata(node, service.id) ||
                      metadata(node, service.id)?.runtime === 'not-installed'
                      ? '计划'
                      : 'Wind Hub'
                    : '外部服务'
                }}
              </div>
            </div>
            <el-button
              v-if="service.managed && metadata(node, service.id)?.runtime === 'not-installed'"
              link
              :disabled="deploying || refreshFailed"
              @click="cancelPlan(node, service.id)"
              >解除分配</el-button
            >
            <el-button
              v-if="service.managed && pending.some((t) => t.name === service.id)"
              link
              :disabled="deploying || refreshFailed"
              @click="configure(node, service.id)"
              >启动选项</el-button
            >
            <el-button
              v-if="
                service.managed &&
                (!metadata(node, service.id) ||
                  metadata(node, service.id)?.runtime === 'not-installed')
              "
              link
              type="primary"
              :disabled="deploying || hostStatus(node) !== 'ready' || refreshFailed"
              @click="deployOne(node, service.id)"
              >部署</el-button
            >
            <el-button
              v-else-if="service.managed"
              link
              type="primary"
              :aria-label="'查看模块 ' + service.id"
              @click="selectUnit(node, service.id)"
              >{{ sampleState(node, service.id) }}</el-button
            >
          </div>
          <el-button
            class="compose-module compose-add"
            :icon="Plus"
            :aria-label="'为 ' + node.hostname + ' 添加模块'"
            :disabled="deploying || refreshFailed"
            @click="openModule(node)"
            >添加模块</el-button
          >
        </div>
      </el-card>
      <el-card v-for="host in external" :key="host.id" class="compose-host" shadow="never">
        <template #header
          ><div class="compose-host-header">
            <strong>{{ host.id }}</strong
            ><el-tag type="info">外部只读</el-tag
            ><span class="app-caption">{{ host.address }}</span>
          </div></template
        >
        <p class="app-caption">
          {{
            refreshFailed || host.ping === null
              ? 'Ping 未知'
              : host.ping
                ? 'Ping 可达'
                : 'Ping 未响应'
          }}
          · 端口连通不代表业务正常
        </p>
        <div class="compose-module-stack">
          <div v-for="service in host.services" :key="service.id" class="infra-line">
            <div>
              <strong>{{ kinds[service.kind] }} · {{ service.id }}</strong>
              <div class="app-caption">{{ service.host }}:{{ service.port }}</div>
            </div>
            <el-tag
              :type="
                refreshFailed || service.tcp === null ? 'info' : service.tcp ? 'success' : 'warning'
              "
              >{{ tcpText(service.tcp) }}</el-tag
            >
          </div>
          <span v-if="!host.services.length" class="app-caption">尚未登记基础设施</span>
        </div>
      </el-card>
    </div>
    <ConfigurationHint
      v-if="!plan.nodes.length && !refreshFailed"
      :message="
        external.length
          ? '当前只有外部服务器，部署应用前请添加受管服务器。'
          : '当前风场尚无服务器，请先添加服务器。'
      "
      local
      to="deployment"
      ><el-button link type="primary" @click="editor = '服务器'"
        >打开服务器管理</el-button
      ></ConfigurationHint
    >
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
          Wind Hub 每个角色只分配一次。保存后请手动部署并启动，默认重启策略为 always。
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
            >保存计划</el-button
          >
        </div>
      </el-form>
    </el-dialog>
  </div>
</template>

<style scoped>
.infra-line {
  display: flex;
  gap: var(--app-space-2);
  align-items: center;
  justify-content: space-between;
  background: var(--app-bg-subtle);
  border: var(--app-line-thin) var(--app-border);
  border-radius: var(--app-panel-radius);
  padding: var(--app-space-2);
  overflow-wrap: anywhere;
  flex-wrap: wrap;
  font-size: var(--app-font-body);
}
.compose-host-header {
  overflow-wrap: anywhere;
}
.compose-deployment {
  container-type: inline-size;
}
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
  border: var(--app-line-thin) var(--app-border);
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
@container (min-width: 34rem) {
  .compose-host-grid:not([data-columns='1']) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (min-width: 52rem) {
  .compose-host-grid:is([data-columns='3'], [data-columns='4']) {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container (min-width: 65rem) {
  .compose-host-grid[data-columns='4'] {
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
.compose-traffic {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  padding-block-start: var(--app-space-2);
  border-block-start: var(--app-line-thin) var(--app-border);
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
  border-radius: var(--app-radius-circle);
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
  border: var(--app-line-thin) var(--el-color-info);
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
