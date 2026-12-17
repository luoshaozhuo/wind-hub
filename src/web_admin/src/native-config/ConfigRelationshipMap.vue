<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  BaseEdge,
  Controls,
  Handle,
  MarkerType,
  Position,
  VueFlow,
  getSmoothStepPath,
  type Edge,
  type Node,
} from '@xyflow/vue'
import { Connection, Lock, Remove } from '@element-plus/icons-vue'
import '@xyflow/vue/style.css'
import DeploymentServerInstances from '../components/configuration/DeploymentServerInstances.vue'
import { readCompose } from '../domain/composeDeployment'
import { useConfigStore } from '../stores/config'
import { getFarmDraft, workingFarmRows } from '../mocks/configDraft'
import type { DraftTable } from '../domain/configDraftSchema'
import ConfigDraftEditor from '../components/workbench/ConfigDraftEditor.vue'
import NativeConfigTable from './NativeConfigTable.vue'
import CompatibleCatalogPanel from './CompatibleCatalogPanel.vue'
import { compatibleCatalog } from './compatibleCatalog'
import { useDrawerContent } from '../composables/useDrawerContent'
import { badgeText, entities, entityBadge, entityStatus, links } from './configMap'
import { releasePreset } from './releaseOriginal'
import {
  getConfigCounts,
  readGraphDictionary,
  readReleasedDictionary,
  type GraphDictionaryData,
} from './database'
import { nativeDraft } from './store'

const props = defineProps<{ farm: string; base: string; native: boolean; initial?: string }>()
const store = useConfigStore()
const seededServers = computed(() => !props.native && props.farm === props.base)
const serverCount = ref(0)
function refreshServers() {
  serverCount.value = props.farm
    ? readCompose(seededServers.value ? '' : props.farm).nodes.length
    : 0
}
watch([() => props.farm, seededServers], refreshServers, { immediate: true })
const selected = ref('')
const drawerOpen = ref(false)
const contentReady = useDrawerContent(drawerOpen, selected)
const error = ref('')
const counts = ref<Record<string, number>>({})
const loaded = ref<{ hash: string; farm: string }>()
const scopeReady = computed(
  () => loaded.value?.hash === nativeDraft.value?.hash && loaded.value?.farm === props.farm,
)
const activeEntity = computed(() => entities.find((item) => item.id === selected.value))
const byId = Object.fromEntries(entities.map((item) => [item.id, item]))
const fallback: Record<string, DraftTable[]> = {
  points: ['point_tables'],
  tables: ['point_tables'],
  pointGroups: ['point_groups'],
  models: ['device_models'],
  groups: ['device_groups'],
  devices: ['instances'],
}
const oldRows = computed(() =>
  !props.native ? workingFarmRows(props.farm, props.base, store) : undefined,
)
const compatDraft = computed(() => (!props.native ? getFarmDraft(props.farm) : undefined))
const actualDictionary = ref<{ hash: string; data: GraphDictionaryData }>()
const releaseDictionary = ref<GraphDictionaryData>({})
const compatible = computed(() =>
  oldRows.value
    ? compatibleCatalog(
        oldRows.value,
        compatDraft.value?.pointCatalog,
        actualDictionary.value?.hash === compatDraft.value?.hash
          ? actualDictionary.value?.data
          : undefined,
        releaseDictionary.value,
      )
    : null,
)
watch(
  [() => compatDraft.value?.hash, () => props.native],
  async (_, __, onCleanup) => {
    const file = compatDraft.value
    if (!file?.native || file.bytes.length > 24 * 1024 * 1024) return
    let active = true
    onCleanup(() => {
      active = false
    })
    try {
      const data = await readGraphDictionary(
        Uint8Array.from(atob(file.bytes), (c) => c.charCodeAt(0)),
        [
          'meta_datatype',
          'meta_protocol_datatype',
          'meta_iec104_type',
          'meta_iec104_cot',
          'meta_quantity',
          'meta_unit',
          'pt_business_point',
        ],
      )
      if (active) actualDictionary.value = { hash: file.hash, data }
    } catch {
      // A compatible file can omit tables or have an unreadable optional dictionary.
      // Leave those entries unknown; only the independently verified built-in dictionary may fill the UI.
    }
  },
  { immediate: true },
)
const totals = computed<Record<string, number>>(() => {
  const old = oldRows.value
  if (!old)
    return { ...(scopeReady.value ? counts.value : {}), deploymentServers: serverCount.value }
  return {
    ...compatible.value?.counts,
    pt_point: old.points.length,
    pt_table: old.point_tables.length,
    pt_group: old.point_groups.length,
    dev_model: old.device_models.length,
    dev_group: old.device_groups.length,
    inst_device: old.instances.length,
    deploymentServers: serverCount.value,
  }
})
const statuses = computed(() =>
  Object.fromEntries(entities.map((item) => [item.id, entityStatus(item, totals.value)])),
)
const currentStatus = computed(() => statuses.value[selected.value])
const drawNodes: Node[] = entities.map((item) => ({
  id: item.id,
  type: 'entity',
  position: { x: item.x, y: item.y },
  data: {},
  focusable: false,
  selectable: false,
  draggable: false,
}))
const fitOptions = { padding: '22px' as const, maxZoom: 1 }
const ariaLabels = {
  'controls.ariaLabel': '配置关系图视图控件',
  'controls.zoomIn.ariaLabel': '放大',
  'controls.zoomOut.ariaLabel': '缩小',
  'controls.fitView.ariaLabel': '适应画布',
}
const edgeDefinitions = Object.fromEntries(links.map((link) => [link.from + ':' + link.to, link]))
const drawEdges: Edge[] = links.map((link) => {
  const id = link.from + ':' + link.to
  const color = 'var(--el-text-color-placeholder)'
  return {
    id,
    source: link.from,
    target: link.to,
    type: 'dependency',
    sourceHandle: id === 'units:business' ? 'up' : 'out',
    targetHandle: id === 'units:business' ? 'below' : 'in',
    markerEnd: { type: MarkerType.ArrowClosed, color, width: 15, height: 15 },
    style: {
      stroke: color,
      strokeWidth: 1.5,
    },
    selectable: false,
    focusable: false,
  }
})
const inLoad = computed(() => props.native && !scopeReady.value && !error.value)
const lockedNodes = computed<Readonly<Record<string, string | undefined>>>(() => {
  if (props.native) return {}
  return { sets: '兼容配置不单独维护测点集，可到点表查看测点。' }
})
const referenceStatus = ref<'loading' | 'unavailable' | ''>('')
const readonlyCompatibility = new Set(['standards', 'units', 'quantities', 'sets'])
const bundledCounts: Partial<Record<string, number>> = releasePreset.seed_rows
const badges = computed(() =>
  Object.fromEntries(
    entities.map((node) => [
      node.id,
      entityBadge(node, statuses.value[node.id]!, {
        native: props.native,
        loading: inLoad.value,
        builtInReference:
          !props.native &&
          ['standards', 'units', 'quantities'].includes(node.id) &&
          referenceStatus.value !== 'unavailable' &&
          node.tables.some(
            (key) => compatible.value?.counts[key] === undefined && !!bundledCounts[key],
          ),
        compatibleReadOnly: !props.native && readonlyCompatibility.has(node.id),
      }),
    ]),
  ),
)
const configured = computed(
  () => Object.values(badges.value).filter((badge) => badge === 'ready').length,
)
const statusText = (id: string) =>
  lockedNodes.value[id] ? '只读' : badgeText[badges.value[id] ?? 'loading']
const nodeUnavailable = (id: string) =>
  !!lockedNodes.value[id] || (props.native && (!scopeReady.value || badges.value[id] === 'blocked'))
const upstreamHint = (id: string) =>
  badges.value[id] === 'blocked'
    ? '先配置：' + statuses.value[id]!.missing.map((key) => byId[key]?.title ?? key).join('、')
    : ''
const compatibleViews = computed(() => compatible.value?.byEntity[selected.value])
watch([contentReady, selected, () => props.native], async ([ready, id, native]) => {
  if (
    !ready ||
    native ||
    !['standards', 'units', 'quantities'].includes(id) ||
    Object.keys(releaseDictionary.value).length ||
    referenceStatus.value === 'loading'
  )
    return
  referenceStatus.value = 'loading'
  try {
    releaseDictionary.value = await readReleasedDictionary()
    referenceStatus.value = ''
  } catch {
    referenceStatus.value = 'unavailable'
  }
})
function openNode(id: string) {
  if (!byId[id] || nodeUnavailable(id)) return
  if (id === 'servers') refreshServers()
  selected.value = id
  drawerOpen.value = true
}
const pendingInitial = ref('')
watch(
  () => props.initial,
  (id) => {
    pendingInitial.value = id ?? ''
  },
  { immediate: true },
)
watch(
  [pendingInitial, scopeReady, () => props.native],
  ([id, ready, native]) => {
    if (!id || (native && !ready)) return
    pendingInitial.value = ''
    openNode(id)
  },
  { immediate: true },
)
watch([currentStatus, scopeReady], ([status, ready]) => {
  if (props.native && ready && status?.state === 'blocked') drawerOpen.value = false
})
watch([() => props.farm, () => props.native], () => {
  drawerOpen.value = false
  selected.value = ''
})
watch(
  [nativeDraft, () => props.farm, () => props.native],
  async ([file, farm, native], _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    error.value = ''
    if (!file || !native) return
    try {
      const result = await getConfigCounts(
        file,
        entities.flatMap((item) => item.tables),
        farm,
      )
      if (active) {
        counts.value = result
        loaded.value = { hash: file.hash, farm }
      }
    } catch (e) {
      if (active) error.value = e instanceof Error ? e.message : String(e)
    }
  },
  { immediate: true },
)
function edgePath(edge: Parameters<typeof getSmoothStepPath>[0] & { id: string }) {
  if (edgeDefinitions[edge.id]?.route !== undefined) {
    const { sourceX: sx, sourceY: sy, targetX: tx, targetY: ty } = edge
    const y = edgeDefinitions[edge.id]!.route
    return (
      'M ' +
      sx +
      ' ' +
      sy +
      ' H ' +
      (sx + 24) +
      ' V ' +
      y +
      ' H ' +
      (tx - 28) +
      ' V ' +
      ty +
      ' H ' +
      tx
    )
  }
  return getSmoothStepPath({ ...edge, borderRadius: 8, offset: 15 })[0]
}
</script>

<template>
  <el-card shadow="never" class="config-map">
    <template #header>
      <div class="admin-diagram-header">
        <div class="admin-diagram-title">
          <el-icon><Connection /></el-icon>
          <h2 class="app-panel-title">配置关系图</h2>
        </div>
        <div class="admin-diagram-legend" aria-label="图例">
          <span class="ready"
            ><i class="diagram-dot" aria-hidden="true" />已配置 {{ configured }}</span
          >
          <span class="builtin"><i class="diagram-dot" aria-hidden="true" />内置字典</span>
          <span class="empty"><i class="diagram-dot" aria-hidden="true" />未配置</span>
          <span class="blocked"
            ><el-icon class="state-icon" aria-hidden="true"><Remove /></el-icon>缺少上游</span
          >
        </div>
      </div>
    </template>
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <div
      v-loading="inLoad"
      class="map-viewport admin-diagram-canvas"
      aria-label="基本配置实体关系图"
    >
      <VueFlow
        id="configuration-relationship-map"
        :nodes="drawNodes"
        :aria-label-config="ariaLabels"
        :edges="drawEdges"
        fit-view
        :fit-view-options="fitOptions"
        :min-zoom="0.14"
        :max-zoom="1.65"
        :zoom-on-scroll="false"
        :nodes-connectable="false"
        :nodes-draggable="false"
        :edges-reconnectable="false"
        :elements-selectable="false"
        :delete-key-code="null"
      >
        <Controls
          position="top-left"
          orientation="horizontal"
          :show-interactive="false"
          :fit-view-options="fitOptions"
        />
        <template #edge-dependency="edge">
          <BaseEdge
            :id="edge.id"
            :path="edgePath(edge)"
            :style="edge.style"
            :marker-end="edge.markerEnd"
          />
        </template>
        <template #node-entity="{ id }">
          <Handle id="in" type="target" :position="Position.Left" class="map-handle" />
          <Handle id="out" type="source" :position="Position.Right" class="map-handle" />
          <Handle
            v-if="id === 'units'"
            id="up"
            type="source"
            :position="Position.Top"
            class="map-handle"
          />
          <Handle
            v-if="id === 'business'"
            id="below"
            type="target"
            :position="Position.Bottom"
            class="map-handle"
          />
          <button
            type="button"
            class="map-node admin-diagram-node nodrag nopan"
            :class="badges[id] ?? 'loading'"
            :aria-label="byId[id]?.title + '，' + statusText(id)"
            :disabled="nodeUnavailable(id)"
            :title="upstreamHint(id) || lockedNodes[id]"
            @click="openNode(id)"
          >
            <span class="node-heading"
              ><strong>{{ byId[id]?.title }}</strong>
              <el-icon v-if="lockedNodes[id]" class="node-lock" aria-hidden="true"
                ><Lock
              /></el-icon>
              <span v-else-if="badges[id] === 'ready' && statuses[id]?.count" class="node-count">{{
                statuses[id]?.count
              }}</span>
            </span>
            <span
              class="node-detail"
              :title="upstreamHint(id) || lockedNodes[id] || byId[id]?.detail"
              >{{
                upstreamHint(id) || lockedNodes[id] || byId[id]?.diagramDetail || byId[id]?.detail
              }}</span
            >
            <span class="node-status">
              <el-icon v-if="!lockedNodes[id] && badges[id] === 'blocked'" aria-hidden="true"
                ><Remove
              /></el-icon>
              <i v-else-if="!lockedNodes[id] && badges[id] !== 'builtin'" class="dot" />
              {{ statusText(id) }}
            </span>
          </button>
        </template>
      </VueFlow>
    </div>
  </el-card>
  <el-drawer
    v-model="drawerOpen"
    append-to-body
    modal-class="config-fast-drawer"
    size="min(820px, 100vw)"
    :title="activeEntity?.title ?? '配置'"
  >
    <template v-if="drawerOpen && activeEntity">
      <p v-if="(!native && selected !== 'servers') || !contentReady" class="entity-summary">
        {{ activeEntity.detail }}
      </p>
      <el-skeleton v-if="!contentReady" :rows="3" animated />
      <DeploymentServerInstances
        v-else-if="selected === 'servers'"
        :key="farm"
        :site-id="farm"
        :seeded="seededServers"
        in-drawer
        @updated="refreshServers"
      />
      <NativeConfigTable
        v-else-if="native"
        :key="activeEntity.id"
        :tables="activeEntity.tables"
        in-drawer
        guided
        :blocked="!scopeReady || !!currentStatus?.missing.length"
      >
        <template #intro>
          <p class="entity-summary">{{ activeEntity.detail }}</p>
          <p v-if="native && selected === 'groups' && !totals.dev_model" class="app-caption">
            新增<el-button
              link
              type="primary"
              :disabled="nodeUnavailable('models')"
              @click="openNode('models')"
              >设备型号</el-button
            >后，当前风场会自动新增机型组；也可在这里新增自定义组。
          </p>
        </template>
      </NativeConfigTable>
      <ConfigDraftEditor
        v-else-if="fallback[selected]"
        :key="activeEntity.id"
        :farm="farm"
        :base="base"
        :tables="fallback[selected]"
        fill-table
        guided
        :drill-points="['sets', 'points', 'tables'].includes(selected)"
      />
      <CompatibleCatalogPanel
        v-else-if="compatibleViews"
        :key="activeEntity.id"
        :views="compatibleViews"
        :reference-status="
          ['standards', 'units', 'quantities'].includes(selected) ? referenceStatus : ''
        "
      />
    </template>
  </el-drawer>
</template>

<style scoped>
.node-heading,
.node-status {
  display: flex;
  align-items: center;
}
.node-status {
  gap: var(--app-space-compact);
}
.dot {
  width: 7px;
  height: 7px;
  flex: 0 0 7px;
  border-radius: var(--app-radius-circle);
  display: inline-block;
  background: currentColor;
}
.ready {
  --graph-accent: var(--el-color-primary);
}
.builtin {
  --graph-accent: var(--el-text-color-secondary);
}
.empty {
  --graph-accent: var(--el-color-warning);
}
.blocked {
  --graph-accent: var(--el-color-danger);
}
.readonly,
.loading {
  --graph-accent: var(--el-text-color-secondary);
}
.admin-diagram-legend > span {
  --diagram-accent: var(--graph-accent, var(--el-text-color-secondary));
}
.map-viewport {
  position: relative;
  height: clamp(390px, 58vh, 640px);
  overflow: hidden;
}
.map-node {
  box-sizing: border-box;
  width: 185px;
  height: 92px;
  overflow: hidden;
  text-align: left;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: var(--app-space-1);
  padding: var(--app-space-2) var(--app-relation-node-padding-x);
  font: inherit;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  pointer-events: auto;
}
.map-node:is(.ready, .empty, .blocked) {
  border-left: var(--app-line-accent) var(--graph-accent);
  color: var(--el-text-color-primary);
}
.map-node.builtin:not(:disabled) {
  color: var(--el-text-color-primary);
}
.map-node:disabled {
  color: var(--el-text-color-secondary);
  cursor: not-allowed;
}
.map-node:not(:disabled):hover,
.map-node:focus-visible {
  border-color: var(--el-color-primary);
  outline: var(--app-line-strong) var(--el-color-primary-light-5);
}
.node-heading {
  width: 100%;
  min-width: 0;
  justify-content: space-between;
  gap: var(--app-relation-node-gap);
  font-size: var(--app-font-diagram-title);
  line-height: var(--app-line-height-dense);
}
.node-heading strong {
  min-width: 0;
  overflow: hidden;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  white-space: normal;
  overflow-wrap: anywhere;
}
.node-lock {
  color: var(--el-text-color-secondary);
  flex: none;
}
.node-status .el-icon {
  font-size: var(--app-font-panel-title);
}
.node-count {
  flex: none;
  font-size: var(--app-font-body);
  border-radius: var(--app-panel-radius);
  padding: var(--app-space-hairline) var(--app-relation-badge-padding-x);
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
}
.node-detail {
  font-size: var(--app-font-body);
  color: var(--el-text-color-secondary);
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.node-status {
  color: var(--graph-accent);
  font-size: var(--app-font-label);
}
.map-handle {
  opacity: 0;
  pointer-events: none;
}
.entity-summary {
  margin-top: 0;
  color: var(--el-text-color-secondary);
}
</style>
