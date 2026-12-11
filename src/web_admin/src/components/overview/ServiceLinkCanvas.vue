<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  Handle,
  MarkerType,
  Position,
  VueFlow,
  type Connection,
  type Edge,
  type Node,
} from '@xyflow/vue'
import '@xyflow/vue/dist/style.css'
import '@xyflow/vue/dist/xy-theme.css'
import { isRole, planLinks, type DeploymentPlan } from '../../domain/deploymentPlan'
import { topologyRole } from '../../domain/topologyPlan'
import { serviceRoutes, serviceLinkChange } from '../../domain/serviceLinks'
import type { Compose } from '../../domain/composeDeployment'
import type { Unit } from '../../domain/overview'

const props = defineProps<{ compose: Compose; plan: DeploymentPlan; units: Unit[] }>()
const emit = defineEmits<{ save: [value: Compose] }>()
const draft = ref<Compose>()
const editing = ref(false)
const message = ref('')
const from = ref('')
const to = ref('')
const changes = ref<{ label: string; added: boolean; source: string; target: string }[]>([])
const current = computed(() => draft.value ?? props.compose)
const plan = computed(() => ({
  ...props.plan,
  links: draft.value ? (draft.value.doc['x-wind-hub-links'] as string[]) : props.plan.links,
}))
const business = computed(() =>
  props.units.filter(
    (u) =>
      (u.runtime === 'running' || u.runtime === 'stopped') &&
      isRole(topologyRole(u, current.value) as Parameters<typeof isRole>[0]),
  ),
)
const unitOf = (role: string) => business.value.find((u) => topologyRole(u, current.value) === role)
const sourceOptions = computed(() =>
  business.value.filter((u) =>
    serviceRoutes.some((r) => r.from === topologyRole(u, current.value) && unitOf(r.to)),
  ),
)
const targetOptions = computed(() =>
  business.value.filter((u) =>
    serviceRoutes.some(
      (r) => r.from === roleOf(from.value) && r.to === topologyRole(u, current.value),
    ),
  ),
)
const roleOf = (id: string) => {
  const u = business.value.find((u) => u.id === id)
  return u ? topologyRole(u, current.value) : ''
}
const matched = computed(() =>
  serviceRoutes.find((r) => r.from === roleOf(from.value) && r.to === roleOf(to.value)),
)
const placements: Record<string, [number, number]> = {
  'collector-realtime': [26, 34],
  'collector-reliable': [26, 135],
  sink: [28, 275],
  'gateway-g1': [285, 130],
  storage: [285, 34],
  'energy-manager': [28, 420],
  commander: [542, 200],
  'gateway-g2': [795, 286],
  'data-generator': [542, 386],
}
function ports(role: string, side: 'from' | 'to') {
  return [
    ...new Set(
      serviceRoutes
        .filter((r) => r[side] === role && unitOf(side === 'from' ? r.to : r.from))
        .map((r) => r.label.split(' · ')[0]!),
    ),
  ]
}
const nodes = computed<Node[]>(() =>
  business.value.map((u) => {
    const role = topologyRole(u, current.value),
      [x, y] = placements[role] ?? [24, 24]
    return {
      id: u.id,
      type: 'service',
      position: { x, y },
      draggable: false,
      data: {
        title: u.title,
        host: u.hostId,
        inputs: ports(role, 'to'),
        outputs: ports(role, 'from'),
      },
    }
  }),
)
const edges = computed<Edge[]>(() =>
  planLinks.flatMap((r) => {
    const a = unitOf(r.from),
      b = unitOf(r.to),
      kind = r.label.split(' · ')[0]!
    if (!a || !b || (!r.fixed && !plan.value.links.includes(r.id))) return []
    return [
      {
        id: r.id,
        source: a.id,
        target: b.id,
        sourceHandle: r.fixed ? 'fixed-out' : kind,
        targetHandle: r.fixed ? 'fixed-in' : kind,
        type: 'smoothstep',
        animated: false,
        reconnectable: false,
        label: r.fixed ? '固定' : kind,
        markerEnd: MarkerType.ArrowClosed,
        class: r.fixed
          ? 'service-edge-fixed'
          : kind === '控制'
            ? 'service-edge-control'
            : 'service-edge-data',
      },
    ]
  }),
)
function liveCheck(c: Connection | Edge) {
  try {
    if (
      !editing.value ||
      !c.source ||
      !c.target ||
      !c.sourceHandle ||
      c.sourceHandle !== c.targetHandle ||
      c.sourceHandle.startsWith('fixed')
    )
      return false
    serviceLinkChange(
      current.value,
      plan.value,
      business.value,
      c.source,
      c.target,
      true,
      c.sourceHandle,
    )
    return true
  } catch {
    return false
  }
}
function mutate(source: string, target: string, enabled: boolean, kind?: string) {
  message.value = ''
  try {
    draft.value = serviceLinkChange(
      current.value,
      plan.value,
      business.value,
      source,
      target,
      enabled,
      kind,
    )
    const route = serviceRoutes.find((r) => r.from === roleOf(source) && r.to === roleOf(target))!
    const label =
      business.value.find((u) => u.id === source)?.title +
      ' → ' +
      business.value.find((u) => u.id === target)?.title
    const previous = changes.value.findIndex((row) => row.label === label)
    if (previous >= 0 && changes.value[previous]!.added !== enabled)
      changes.value.splice(previous, 1)
    else changes.value.push({ label, added: enabled, source, target })
    if (!changes.value.length) draft.value = undefined
    from.value = source
    to.value = target
    if (route.id === 'g1-command')
      message.value = 'Gateway G1 控制链会与固定规则要求的 DCEMS 段一起处理。'
  } catch (e) {
    message.value = e instanceof Error ? e.message : '无法修改连接。'
  }
}
function connect(c: Connection) {
  if (c.source && c.target) mutate(c.source, c.target, true, c.sourceHandle ?? undefined)
}
function cancel() {
  editing.value = false
  draft.value = undefined
  changes.value = []
  message.value = ''
  from.value = ''
  to.value = ''
}
function save() {
  if (!draft.value || !changes.value.length) return
  const valid = changes.value.every((row) =>
    [row.source, row.target].every((id) => business.value.some((u) => u.id === id)),
  )
  if (!valid) {
    message.value = '部署状态已变化，请放弃草稿后重试。'
    return
  }
  emit('save', draft.value)
  cancel()
}
function focusNode(id: string) {
  if (!editing.value) return
  if (sourceOptions.value.some((u) => u.id === id)) {
    from.value = id
    to.value = ''
    return
  }
  const source = sourceOptions.value.find((u) =>
    serviceRoutes.some((r) => r.from === roleOf(u.id) && r.to === roleOf(id)),
  )
  if (source) {
    from.value = source.id
    to.value = id
  }
}
</script>
<template>
  <el-card shadow="never" class="link-workbench">
    <template #header>
      <div class="link-header">
        <div>
          <h2 class="app-panel-title">业务服务链路</h2>
          <p class="app-caption">只编辑已部署的业务服务。中间件与固定依赖不参与手动连线。</p>
        </div>
        <div class="app-actions">
          <el-button
            v-if="!editing"
            type="primary"
            :disabled="!sourceOptions.length"
            @click="editing = true"
            >编辑链路</el-button
          >
          <template v-else
            ><el-button @click="cancel">放弃草稿</el-button
            ><el-button type="primary" :disabled="!changes.length" @click="save"
              >保存链路</el-button
            ></template
          >
        </div>
      </div>
    </template>
    <el-empty
      v-if="!nodes.length"
      description="当前风场尚未部署可显示的业务服务"
      :image-size="72"
    />
    <template v-else>
      <div class="link-legend app-caption">
        <span>实线：数据流</span><span>虚线：控制流</span><span>灰线：固定关系</span
        ><el-tag size="small" effect="plain">配置图 · 非连通检测</el-tag>
      </div>
      <div class="link-viewport" aria-label="业务服务连线画布">
        <VueFlow
          id="service-link-canvas"
          :nodes="nodes"
          :edges="edges"
          fit-view
          :min-zoom="0.25"
          :max-zoom="1.5"
          :nodes-connectable="editing"
          :nodes-draggable="false"
          :delete-key-code="null"
          :edges-reconnectable="false"
          :is-valid-connection="liveCheck"
          @connect="connect"
          @node-click="focusNode($event.node.id)"
          @connect-end="
            (event) => {
              if (editing && !event.connectionState.isValid)
                message = '连接未创建：请选择方向和类型匹配、尚未连接的端口。'
            }
          "
        >
          <template #node-service="{ id, data }">
            <div
              class="service-node"
              :class="{ 'service-node-selected': from === id || to === id }"
            >
              <Handle
                id="fixed-in"
                type="target"
                :position="Position.Left"
                class="fixed-handle"
                :is-connectable="false"
              />
              <Handle
                id="fixed-out"
                type="source"
                :position="Position.Right"
                class="fixed-handle"
                :is-connectable="false"
              />
              <Handle
                v-for="(kind, i) in data.inputs"
                :key="kind"
                :id="kind"
                type="target"
                :position="Position.Left"
                :is-connectable="editing"
                :style="{ top: 36 + Number(i) * 24 + 'px' }"
                :class="'typed-handle ' + (kind === '控制' ? 'is-control' : 'is-data')"
                :aria-label="data.title + ' ' + kind + '输入'"
              />
              <Handle
                v-for="(kind, i) in data.outputs"
                :key="kind"
                :id="kind"
                type="source"
                :position="Position.Right"
                :is-connectable="editing"
                :style="{ top: 36 + Number(i) * 24 + 'px' }"
                :class="'typed-handle ' + (kind === '控制' ? 'is-control' : 'is-data')"
                :aria-label="data.title + ' ' + kind + '输出'"
              />
              <strong>{{ data.title }}</strong
              ><span>{{ data.host }}</span>
            </div>
          </template>
        </VueFlow>
      </div>
      <div v-if="editing" class="link-form">
        <p class="app-caption">从右侧输出端拖到左侧输入端，也可在这里选择上下游。</p>
        <div class="app-actions">
          <el-select v-model="from" aria-label="上游服务" placeholder="选择上游" @change="to = ''">
            <el-option v-for="u in sourceOptions" :key="u.id" :label="u.title" :value="u.id" />
          </el-select>
          <el-select v-model="to" aria-label="下游服务" placeholder="选择下游" :disabled="!from">
            <el-option v-for="u in targetOptions" :key="u.id" :label="u.title" :value="u.id" />
          </el-select>
          <el-button
            v-if="matched && plan.links.includes(matched.id)"
            @click="mutate(from, to, false)"
            >移除连接</el-button
          >
          <el-button v-else :disabled="!matched" @click="mutate(from, to, true)"
            >添加连接</el-button
          >
        </div>
        <p v-if="message" role="status" class="app-caption">{{ message }}</p>
        <ul v-if="changes.length" aria-label="待保存变更">
          <li v-for="row in changes" :key="row.label">
            {{ row.added ? '新增' : '移除' }}：{{ row.label }}
          </li>
        </ul>
      </div>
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
  height: clamp(300px, 48vh, 490px);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.service-node {
  min-width: 148px;
  min-height: 71px;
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
.fixed-handle {
  opacity: 0;
  pointer-events: none;
}
.typed-handle {
  width: 13px;
  height: 13px;
  border: 2px solid var(--el-bg-color);
}
.typed-handle.is-data {
  background: var(--el-color-primary);
}
.typed-handle.is-control {
  background: var(--el-color-warning);
}
.typed-handle.valid {
  outline: 2px solid var(--el-color-success);
}
.link-viewport :deep(.service-edge-fixed .vue-flow__edge-path) {
  stroke: var(--el-color-info);
}
.link-viewport :deep(.service-edge-data .vue-flow__edge-path) {
  stroke: var(--el-color-primary);
  stroke-width: 2;
}
.link-viewport :deep(.service-edge-control .vue-flow__edge-path) {
  stroke: var(--el-color-warning);
  stroke-width: 2;
  stroke-dasharray: 6 4;
}
.link-form {
  margin-top: var(--app-space-3);
}
.link-form .el-select {
  width: var(--app-field-width-md);
}
</style>
