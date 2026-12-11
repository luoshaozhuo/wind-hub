<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Handle,
  MarkerType,
  Position,
  VueFlow,
  type Connection,
  type ConnectEndEvent,
  type Edge,
  type Node,
} from '@xyflow/vue'
import '@xyflow/vue/style.css'
import { planLinks, type DeploymentPlan } from '../../domain/deploymentPlan'
import {
  canvasLinks,
  canvasPeers,
  routeBetween,
  routePort,
  serviceLinkChange,
  serviceRoutes,
  type CanvasPeer,
} from '../../domain/serviceLinks'
import {
  displayRuntime,
  getHostObservation,
  reachLabel,
  runtimeLabel,
  type Overview,
  type Selection,
} from '../../domain/overview'
import type { Compose } from '../../domain/composeDeployment'

type Change = { source: string; target: string; enabled: boolean; label: string }
type Port = { name: string; editable: boolean }
const props = defineProps<{
  compose: Compose
  plan: DeploymentPlan
  data: Overview
  apply: (changes: Change[]) => Promise<void>
}>()
const emit = defineEmits<{ select: [selection: Selection] }>()
const editing = ref(false),
  saving = ref(false),
  message = ref(''),
  applied = ref(false)
const draft = ref<Compose>(),
  from = ref(''),
  to = ref(''),
  changes = ref<Change[]>([])
const current = computed(() => draft.value ?? props.compose)
const plan = computed(() => ({
  ...props.plan,
  links: draft.value ? (draft.value.doc['x-wind-hub-links'] as string[]) : props.plan.links,
}))
const peers = computed(() => canvasPeers(props.data, current.value))
const activeLinks = computed(() => canvasLinks(current.value, plan.value, props.data))
const peerOf = (id: string) => peers.value.find((p) => p.id === id)
const available = (source: string, target: string) => {
  if (!peerOf(source)?.editable || !peerOf(target)?.editable) return
  return routeBetween(source, target, peers.value)
}
const sourceOptions = computed(() =>
  peers.value.filter((p) => peers.value.some((t) => available(p.id, t.id))),
)
const targetOptions = computed(() => peers.value.filter((p) => available(from.value, p.id)))
const matched = computed(() => available(from.value, to.value))
const already = computed(() => !!matched.value && plan.value.links.includes(matched.value.id))
const labels = computed(() => new Map(peers.value.map((peer) => [peer.id, peer.title])))
const placements: Record<string, [number, number]> = {
  devices: [28, 219],
  'collector-reliable': [230, 20],
  'collector-realtime': [230, 147],
  'gateway-g2': [230, 381],
  'data-generator': [28, 480],
  nats: [432, 103],
  sink: [634, 103],
  kafka: [836, 20],
  storage: [1038, 20],
  tdengine: [1240, 20],
  redis: [836, 163],
  'energy-manager': [1038, 187],
  commander: [836, 401],
  'gateway-g1': [836, 286],
  dcems: [1038, 331],
}
function ports(peer: CanvasPeer, side: 'from' | 'to'): Port[] {
  const schema = planLinks.filter((r) => r[side] === peer.role)
  const routePorts = schema.map(routePort)
  for (const link of activeLinks.value)
    if (link[side] === peer.id) routePorts.push(link.kind === 'control' ? '控制' : '数据')
  return [...new Set(routePorts)]
    .sort((a, b) => a.localeCompare(b, 'zh-CN'))
    .map((name) => ({
      name,
      editable:
        peer.editable && serviceRoutes.some((r) => r[side] === peer.role && routePort(r) === name),
    }))
}
const nodes = computed<Node[]>(() => {
  const counts = new Map<string, number>()
  return peers.value.map((p, i) => {
    const ordinal = counts.get(p.role) ?? 0
    counts.set(p.role, ordinal + 1)
    const [x, y] = ordinal
      ? [1240, 225 + ordinal * 105]
      : (placements[p.role] ?? [28 + i * 47, 600])
    const unit = props.data.units.find((u) => u.id === p.id)
    const status = unit
      ? displayRuntime(unit.runtime, getHostObservation(props.data.hosts, unit.hostId))
      : undefined
    const observed =
      status === 'unreachable' ? '主机通信异常' : status ? runtimeLabel[status] : undefined
    const ep = props.data.endpoints.find((e) => e.id === p.id)
    return {
      id: p.id,
      type: 'service',
      draggable: false,
      position: { x, y },
      data: {
        title: p.title,
        detail: p.detail,
        status:
          observed ??
          (ep
            ? ep.peers.filter((check) => check.state === 'reachable').length + '/' + ep.peers.length
            : ''),
        inputs: ports(p, 'to'),
        outputs: ports(p, 'from'),
      },
    }
  })
})
const edges = computed<Edge[]>(() =>
  activeLinks.value.map((link) => ({
    id: link.id,
    source: link.from,
    target: link.to,
    sourceHandle: link.kind === 'control' ? '控制' : '数据',
    targetHandle: link.kind === 'control' ? '控制' : '数据',
    type: 'smoothstep',
    reconnectable: false,
    markerEnd: MarkerType.ArrowClosed,
    label: editing.value ? (link.editable ? '' : '固定') : reachLabel[link.state],
    class:
      'applied-edge edge-' +
      (editing.value ? (link.editable ? link.kind : 'fixed') : link.state) +
      (editing.value && selectedEdge.value === link.id ? ' edge-focus' : ''),
  })),
)
const selectedEdge = ref('')
function validate(c: Connection | Edge) {
  if (!c.source || !c.target || !c.sourceHandle || c.sourceHandle !== c.targetHandle)
    throw Error('请将同类型的输出端接到输入端。')
  return serviceLinkChange(
    current.value,
    plan.value,
    props.data.units,
    c.source,
    c.target,
    true,
    c.sourceHandle,
    props.data.endpoints,
    true,
  )
}
function liveCheck(c: Connection | Edge) {
  if (!editing.value || saving.value) return false
  try {
    validate(c)
    return true
  } catch {
    return false
  }
}
function endLink({ connectionState }: ConnectEndEvent) {
  if (!editing.value || connectionState.isValid) return
  const a = connectionState.fromNode?.id,
    b = connectionState.toNode?.id
  if (a && b && connectionState.fromHandle?.type === 'source') {
    try {
      validate({
        source: a,
        target: b,
        sourceHandle: connectionState.fromHandle.id ?? null,
        targetHandle: connectionState.toHandle?.id ?? null,
      })
    } catch (error) {
      message.value = error instanceof Error ? error.message : '连接未创建。'
      return
    }
  }
  message.value = '连接未创建。请拖到可接入的同类输入端。'
}
function mutate(source: string, target: string, enabled: boolean, kind?: string) {
  message.value = ''
  try {
    const next = serviceLinkChange(
      current.value,
      plan.value,
      props.data.units,
      source,
      target,
      enabled,
      kind,
      props.data.endpoints,
      true,
    )
    const change = {
      source,
      target,
      enabled,
      label: labels.value.get(source) + ' → ' + labels.value.get(target),
    }
    const previous = changes.value.findIndex((x) => x.source === source && x.target === target)
    if (previous >= 0 && changes.value[previous]!.enabled !== enabled)
      changes.value.splice(previous, 1)
    else changes.value.push(change)
    draft.value = changes.value.length ? next : undefined
    from.value = source
    to.value = target
  } catch (error) {
    message.value = error instanceof Error ? error.message : '无法修改连接。'
  }
}
function connect(c: Connection) {
  if (editing.value && !saving.value) mutate(c.source, c.target, true, c.sourceHandle ?? undefined)
}
function selectEdge(id: string) {
  const edge = activeLinks.value.find((link) => link.id === id)
  if (!edge) return
  selectedEdge.value = id
  if (!editing.value) {
    message.value =
      labels.value.get(edge.from) +
      ' → ' +
      labels.value.get(edge.to) +
      ' · ' +
      reachLabel[edge.state]
    return
  }
  if (!edge.editable) {
    message.value = '固定或只读链路，不能修改。'
    return
  }
  message.value = ''
  from.value = edge.from
  to.value = edge.to
}
function selectNode(id: string) {
  const peer = peerOf(id)
  if (!peer) return
  if (!editing.value) {
    emit('select', { kind: peer.endpoint ? 'endpoint' : 'unit', id })
    return
  }
  const src = sourceOptions.value.find((p) => !!available(p.id, id))
  if (from.value && available(from.value, id)) to.value = id
  else if (sourceOptions.value.some((p) => p.id === id)) {
    from.value = id
    to.value = ''
  } else if (src) {
    from.value = src.id
    to.value = id
  } else message.value = '此模块只有固定依赖，或当前没有已部署的可选对端。'
}
function leave() {
  editing.value = false
  draft.value = undefined
  changes.value = []
  from.value = ''
  to.value = ''
  message.value = ''
  selectedEdge.value = ''
}
function begin() {
  editing.value = true
  message.value = ''
}
async function save() {
  if (saving.value || !changes.value.length) return
  saving.value = true
  message.value = ''
  try {
    await props.apply(changes.value)
    leave()
    applied.value = true
  } catch (error) {
    message.value = error instanceof Error ? error.message : '未能保存，草稿已保留。'
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <el-card shadow="never" class="link-workbench">
    <template #header>
      <div class="link-header">
        <div>
          <h2 class="app-panel-title">服务链路</h2>
          <p class="app-caption">
            {{
              editing
                ? '右侧输出拖到左侧输入，或点击现有连线后移除。灰色端口不可编辑。'
                : '显示当前已生效的拓扑及 Mock 观测状态。点击节点查看模块详情。'
            }}
          </p>
        </div>
        <div class="app-actions">
          <el-tag v-if="!editing && applied" type="success" effect="plain" role="status"
            >已保存并生效</el-tag
          >
          <el-button v-if="!editing" type="primary" :disabled="!sourceOptions.length" @click="begin"
            >编辑链路</el-button
          >
          <template v-else>
            <el-button :disabled="saving" @click="leave">{{
              changes.length ? '放弃草稿' : '退出编辑'
            }}</el-button>
            <el-button type="primary" :loading="saving" :disabled="!changes.length" @click="save"
              >保存并生效{{ changes.length ? '（' + changes.length + '）' : '' }}</el-button
            >
          </template>
        </div>
      </div>
    </template>
    <el-empty
      v-if="!nodes.length"
      description="当前风场尚未部署可显示的业务服务"
      :image-size="72"
    />
    <template v-else>
      <div class="link-legend app-caption" aria-label="链路图例">
        <template v-if="editing"
          ><span>蓝：数据</span><span>橙：控制</span><span>灰：固定或只读</span></template
        >
        <template v-else
          ><el-tag size="small" type="success" effect="plain">正常</el-tag
          ><el-tag size="small" type="danger" effect="plain">异常</el-tag
          ><el-tag size="small" type="info" effect="plain">未检测</el-tag></template
        >
      </div>
      <div class="link-viewport" aria-label="业务服务连线画布">
        <VueFlow
          id="service-link-canvas"
          :nodes="nodes"
          :edges="edges"
          fit-view
          :min-zoom="0.15"
          :max-zoom="1.5"
          :nodes-connectable="editing && !saving"
          :nodes-draggable="false"
          :delete-key-code="null"
          :edges-reconnectable="false"
          @connect="connect"
          @connect-end="endLink"
          @click-connect-end="endLink"
          @node-click="selectNode($event.node.id)"
          @edge-click="selectEdge($event.edge.id)"
        >
          <template #node-service="{ id, data }">
            <div
              class="service-node"
              :class="{ 'service-node-selected': editing && (from === id || to === id) }"
            >
              <Handle
                v-for="(port, i) in data.inputs as Port[]"
                :key="port.name"
                :id="port.name"
                type="target"
                :position="Position.Left"
                :is-connectable="editing && port.editable && !saving"
                :is-valid-connection="liveCheck"
                :is-connectable-start="false"
                :style="{ top: 32 + Number(i) * 23 + 'px' }"
                :class="[
                  'typed-handle',
                  editing && port.editable
                    ? port.name === '控制'
                      ? 'is-control'
                      : 'is-data'
                    : 'is-readonly',
                ]"
                :title="port.name + '输入' + (port.editable ? '' : ' · 只读')"
                :aria-label="data.title + ' ' + port.name + '输入'"
              />
              <Handle
                v-for="(port, i) in data.outputs as Port[]"
                :key="port.name"
                :id="port.name"
                type="source"
                :position="Position.Right"
                :is-connectable="editing && port.editable && !saving"
                :is-valid-connection="liveCheck"
                :is-connectable-end="false"
                :style="{ top: 32 + Number(i) * 23 + 'px' }"
                :class="[
                  'typed-handle',
                  editing && port.editable
                    ? port.name === '控制'
                      ? 'is-control'
                      : 'is-data'
                    : 'is-readonly',
                ]"
                :title="port.name + '输出' + (port.editable ? '' : ' · 只读')"
                :aria-label="data.title + ' ' + port.name + '输出'"
              />
              <strong>{{ data.title }}</strong
              ><span
                >{{ data.detail
                }}<template v-if="!editing && data.status"> · {{ data.status }}</template></span
              >
            </div>
          </template>
        </VueFlow>
      </div>
      <div v-if="editing" class="link-form">
        <div class="app-actions">
          <el-select v-model="from" aria-label="上游服务" placeholder="选择上游" @change="to = ''">
            <el-option v-for="p in sourceOptions" :key="p.id" :label="p.title" :value="p.id" />
          </el-select>
          <el-select v-model="to" aria-label="下游服务" placeholder="选择下游" :disabled="!from">
            <el-option v-for="p in targetOptions" :key="p.id" :label="p.title" :value="p.id" />
          </el-select>
          <el-button v-if="already" :disabled="saving" @click="mutate(from, to, false)"
            >移除连接</el-button
          >
          <el-button v-else :disabled="!matched || saving" @click="mutate(from, to, true)"
            >添加连接</el-button
          >
        </div>
        <ul v-if="changes.length" aria-label="待生效变更">
          <li v-for="row in changes" :key="row.source + '-' + row.target">
            {{ row.enabled ? '新增' : '移除' }}：{{ row.label }}
          </li>
        </ul>
        <p v-else class="app-caption">发生变更后才能保存。</p>
      </div>
      <p v-if="message" class="app-caption" role="status">{{ message }}</p>
    </template>
  </el-card>
</template>
<style scoped>
.link-header,
.link-legend,
.link-form .app-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-3);
}
.link-header {
  justify-content: space-between;
}
.link-legend {
  padding-block-end: var(--app-space-2);
}
.link-viewport {
  height: clamp(330px, 52vh, 535px);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.service-node {
  width: 158px;
  min-height: 74px;
  display: grid;
  align-content: center;
  gap: var(--app-space-1);
  position: relative;
  background: var(--el-bg-color);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  padding: var(--app-space-2) var(--app-space-3);
}
.service-node strong {
  font-weight: var(--app-font-weight-medium);
}
.service-node span {
  font-size: var(--app-font-caption);
  color: var(--el-text-color-secondary);
}
.service-node-selected {
  border-color: var(--el-color-primary);
}
.typed-handle {
  width: 18px;
  height: 18px;
  border: 2px solid var(--el-bg-color);
}
.typed-handle.is-data {
  background: var(--el-color-primary);
}
.typed-handle.is-control {
  background: var(--el-color-warning);
}
.typed-handle.is-readonly {
  background: var(--el-color-info);
  width: 13px;
  height: 13px;
}
.typed-handle.valid {
  outline: 2px solid var(--el-color-success);
}
.link-viewport :deep(.applied-edge .vue-flow__edge-path) {
  stroke-width: 2;
}
.link-viewport :deep(.edge-fixed .vue-flow__edge-path),
.link-viewport :deep(.edge-not-checked .vue-flow__edge-path) {
  stroke: var(--el-color-info);
}
.link-viewport :deep(.edge-data .vue-flow__edge-path) {
  stroke: var(--el-color-primary);
}
.link-viewport :deep(.edge-control .vue-flow__edge-path) {
  stroke: var(--el-color-warning);
  stroke-dasharray: 6 4;
}
.link-viewport :deep(.edge-reachable .vue-flow__edge-path) {
  stroke: var(--el-color-success);
}
.link-viewport :deep(.edge-unreachable .vue-flow__edge-path) {
  stroke: var(--el-color-danger);
}
.link-viewport :deep(.edge-focus .vue-flow__edge-path) {
  stroke-width: 4;
}
.link-form {
  margin-top: var(--app-space-3);
}
.link-form .el-select {
  width: var(--app-field-width-md);
}
</style>
