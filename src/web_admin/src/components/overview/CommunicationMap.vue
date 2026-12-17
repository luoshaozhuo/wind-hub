<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  currentEdgeState,
  getHostObservation,
  reachLabel,
  topologyNodes,
  type Overview,
  type Selection,
} from '../../domain/overview'
import OverviewCommunicationTag from './OverviewCommunicationTag.vue'
import TopologyLinkEditor from './TopologyLinkEditor.vue'
import type { Compose } from '../../domain/composeDeployment'
import { peerName, type DeploymentPlan } from '../../domain/deploymentPlan'
import {
  editableLinks,
  instanceIdentity,
  linkBindings,
  topologyRole,
} from '../../domain/topologyPlan'
import OverviewNodeCard from './OverviewNodeCard.vue'

const props = defineProps<{
  data: Overview
  selection: Selection | null
  compose: Compose
  plan: DeploymentPlan
  editable: boolean
}>()
const emit = defineEmits<{
  select: [selection: Selection]
  save: [compose: Compose, target: string]
}>()
const editing = ref(false)
const focused = ref<string>()
const focusedRoute = ref<string>()
const visibleUnits = computed(() =>
  props.data.units.filter(({ runtime }) => runtime !== 'not-installed'),
)
const installedUnits = computed(() =>
  visibleUnits.value.filter(({ runtime }) => runtime === 'running' || runtime === 'stopped'),
)
const focus = computed(() => installedUnits.value.find(({ id }) => id === focused.value))
const configuredLinks = computed(() => {
  const bindings = linkBindings(props.compose)
  const name = (role: Parameters<typeof peerName>[0], key: unknown) => {
    if (key === 'dcems' || key === 'devices') return peerName(role)
    const unit = visibleUnits.value.find((entry) => instanceIdentity(entry, props.compose) === key)
    return unit
      ? unit.title + ' · ' + unit.hostId + ' / ' + unit.hostname
      : peerName(role) + '（实例待确认）'
  }
  return editableLinks.flatMap((link) => {
    const binding = bindings[link.id] as { from?: unknown; to?: unknown } | undefined
    return link.id !== 'dcems-g1' && binding && props.plan.links.includes(link.id)
      ? [{ id: link.id, label: name(link.from, binding.from) + ' → ' + name(link.to, binding.to) }]
      : []
  })
})
function editLink(id: string) {
  focused.value = undefined
  focusedRoute.value = id
  editing.value = true
}

function closeEditor() {
  editing.value = false
  focused.value = undefined
  focusedRoute.value = undefined
}
function clickNode(kind: Selection['kind'], id: string) {
  if (props.editable && editing.value && kind === 'unit') {
    if (installedUnits.value.some((unit) => unit.id === id)) {
      focusedRoute.value = undefined
      focused.value = id
    }
    return
  }
  emit('select', { kind, id })
}
function saveLinks(compose: Compose, target: string) {
  emit('save', compose, target)
  closeEditor()
}
const flowTypes = [
  ['data', '数据流'],
  ['control', '控制流'],
] as const
const reachStates = ['reachable', 'unreachable', 'not-checked'] as const
const sharedConfig = computed(() =>
  visibleUnits.value.find((unit) => topologyRole(unit, props.compose) === 'configuration'),
)
const flowEdges = computed(() =>
  props.data.edges
    .filter(
      ({ kind, from, to }) =>
        kind !== 'config' && drawnIds.value.has(from) && drawnIds.value.has(to),
    )
    .map((edge) => ({ ...edge, state: currentEdgeState(edge, props.data) })),
)
const hostReachability = (hostId: string) => getHostObservation(props.data.hosts, hostId)
const nodes = computed(() =>
  topologyNodes.flatMap((node) => {
    const entry =
      node.kind === 'unit'
        ? (visibleUnits.value.find((item) => item.id === node.id) ??
          installedUnits.value.find(
            (item) =>
              topologyRole(item, props.compose) ===
              (node.id === 'collector' ? 'collector-realtime' : node.id),
          ))
        : props.data.endpoints.find((item) => item.id === node.id)
    return entry ? [{ ...node, id: entry.id, entry }] : []
  }),
)
const drawnIds = computed(() => new Set(nodes.value.map(({ id }) => id)))
const extraUnits = computed(() =>
  installedUnits.value.filter(
    (unit) => !drawnIds.value.has(unit.id) && unit.id !== sharedConfig.value?.id,
  ),
)
</script>

<template>
  <div class="overview-communication">
    <el-card v-if="sharedConfig" shadow="never" class="overview-shared-config">
      <div class="overview-shared-config-row">
        <div>
          <h2 class="app-panel-title">共享配置服务</h2>
          <span class="app-caption">为各业务模块提供运行配置</span>
        </div>
        <OverviewNodeCard
          :entry="sharedConfig"
          :host-reachability="hostReachability(sharedConfig.hostId)"
          :selected="selection?.id === sharedConfig.id"
          compact
          @select="emit('select', { kind: 'unit', id: sharedConfig.id })"
        />
      </div>
    </el-card>
    <el-card shadow="never">
      <template #header>
        <div class="overview-legend">
          <h2 class="app-body overview-legend-title">通信图例</h2>
          <ul class="overview-legend-items" aria-label="连线类型">
            <li v-for="[kind, label] in flowTypes" :key="kind" class="app-body">
              <svg viewBox="0 0 36 12" aria-hidden="true">
                <path d="M1 6H29" class="overview-edge" :class="`edge-${kind}`" fill="none" />
                <path d="M29 2L35 6L29 10Z" class="overview-arrow" />
              </svg>
              {{ label }}
            </li>
          </ul>
          <ul class="overview-legend-items overview-legend-status" aria-label="链路检测状态">
            <li v-for="state in reachStates" :key="state">
              <OverviewCommunicationTag :state="state" />
            </li>
          </ul>
          <el-button
            v-if="editable"
            class="topology-edit-toggle"
            :aria-expanded="editing"
            @click="editing ? closeEditor() : (editing = true)"
          >
            {{ editing ? '结束编辑' : '配置连接' }}
          </el-button>
        </div>
      </template>
      <TopologyLinkEditor
        v-if="editable && editing"
        :compose="compose"
        :plan="plan"
        :units="data.units"
        :focus="focus"
        :initial-route="focusedRoute"
        @save="saveLinks"
        @cancel="closeEditor"
      />
      <div
        v-if="configuredLinks.length && !editing"
        class="topology-extra topology-saved"
        aria-label="Mock 配置连接"
      >
        <span class="app-caption">Mock 已配置（非检测结果）</span>
        <template v-for="link in configuredLinks" :key="link.id">
          <el-button v-if="editable" plain size="small" @click="editLink(link.id)">{{
            link.label
          }}</el-button>
          <el-tag v-else effect="plain" type="info">{{ link.label }}</el-tag>
        </template>
      </div>
      <div class="overview-map-scroll" tabindex="0" aria-label="通信拓扑，可横向滚动">
        <div class="overview-map">
          <svg viewBox="0 40 1140 522" aria-hidden="true">
            <defs>
              <marker
                id="overview-arrow"
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto"
              >
                <path d="M0 0L6 3L0 6Z" class="overview-arrow" />
              </marker>
            </defs>
            <g v-for="edge in flowEdges" :key="edge.id">
              <path
                class="overview-edge"
                :class="`edge-${edge.kind}`"
                :d="edge.path"
                fill="none"
                marker-end="url(#overview-arrow)"
              />
              <text
                v-if="edge.state"
                :x="edge.labelX"
                :y="edge.labelY"
                text-anchor="middle"
                :class="`link-${edge.state}`"
              >
                {{ reachLabel[edge.state] }}
              </text>
            </g>
          </svg>
          <OverviewNodeCard
            v-for="node in nodes"
            :key="node.id"
            class="overview-map-node"
            :entry="node.entry"
            :host-reachability="
              'hostId' in node.entry ? hostReachability(node.entry.hostId) : undefined
            "
            :selected="editing ? focused === node.id : selection?.id === node.id"
            compact
            :style="{
              left: `${node.x / 11.4}%`,
              top: `${(node.y - 40) / 5.22}%`,
              width: `${node.width / 11.4}%`,
            }"
            @select="clickNode(node.kind, node.id)"
          />
        </div>
      </div>
      <div v-if="extraUnits.length" class="topology-extra" aria-label="其他已安装实例">
        <span class="app-caption">其他已安装实例</span>
        <el-button
          v-for="unit in extraUnits"
          :key="unit.id"
          size="small"
          plain
          :type="editing && focused === unit.id ? 'primary' : 'default'"
          @click="clickNode('unit', unit.id)"
        >
          {{ unit.title }} · {{ unit.hostId }}
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.topology-edit-toggle {
  margin-inline-start: auto;
}
.topology-extra {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
}
.topology-saved {
  padding-block-end: var(--app-space-2);
}
.topology-extra .el-button + .el-button {
  margin-inline-start: 0;
}
</style>
