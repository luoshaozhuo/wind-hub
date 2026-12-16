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
import { CircleCheck, Connection, Right } from '@element-plus/icons-vue'
import '@xyflow/vue/style.css'
import { useConfigStore } from '../stores/config'
import { getFarmDraft, workingFarmRows } from '../mocks/configDraft'
import type { DraftTable } from '../domain/configDraftSchema'
import ConfigDraftEditor from '../components/workbench/ConfigDraftEditor.vue'
import NativeConfigTable from './NativeConfigTable.vue'
import CompatibleCatalogPanel from './CompatibleCatalogPanel.vue'
import { compatibleCatalog } from './compatibleCatalog'
import { useDrawerContent } from '../composables/useDrawerContent'
import { entities, entityStatus, links } from './configMap'
import {
  getConfigCounts,
  readGraphDictionary,
  readReleasedDictionary,
  type GraphDictionaryData,
} from './database'
import { nativeDraft } from './store'

const props = defineProps<{ farm: string; base: string; native: boolean; initial?: string }>()
const store = useConfigStore()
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
      )
      if (active) actualDictionary.value = { hash: file.hash, data }
    } catch {
      // A compatible file can omit tables or have an unreadable optional dictionary.
      // Leave those entries unknown; only the independently verified built-in dictionary may fill the UI.
    }
  },
  { immediate: true },
)
const totals = computed(() => {
  const old = oldRows.value
  if (!old) return scopeReady.value ? counts.value : {}
  return {
    ...compatible.value?.counts,
    pt_point: old.points.length,
    pt_table: old.point_tables.length,
    pt_group: old.point_groups.length,
    dev_model: old.device_models.length,
    dev_group: old.device_groups.length,
    inst_device: old.instances.length,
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
const fitOptions = { padding: 0.14, maxZoom: 1 }
const ariaLabels = {
  'controls.ariaLabel': '配置关系图视图控件',
  'controls.zoomIn.ariaLabel': '放大',
  'controls.zoomOut.ariaLabel': '缩小',
  'controls.fitView.ariaLabel': '适应画布',
}
const edgeDefinitions = Object.fromEntries(links.map((link) => [link.from + ':' + link.to, link]))
const drawEdges = computed<Edge[]>(() =>
  links.map((link) => {
    const id = link.from + ':' + link.to
    const color =
      statuses.value[link.from]?.state === 'ready'
        ? 'var(--el-color-primary-light-3)'
        : 'var(--el-border-color-darker)'
    return {
      id,
      source: link.from,
      target: link.to,
      type: 'dependency',
      sourceHandle: link.kind === 'automatic' ? 'down' : 'out',
      targetHandle: link.kind === 'automatic' ? 'up' : 'in',
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 15, height: 15 },
      style: { stroke: color, strokeWidth: 1.5, strokeDasharray: link.kind ? '5 4' : undefined },
      selectable: false,
      focusable: false,
    }
  }),
)
const inLoad = computed(() => props.native && !scopeReady.value && !error.value)
const configured = computed(
  () => Object.values(statuses.value).filter((s) => s.state === 'ready').length,
)
const referenceStatus = ref<'loading' | 'unavailable' | ''>('')
const compatibleViews = computed(() => compatible.value?.byEntity[selected.value])
watch([contentReady, selected, () => props.native], async ([ready, id, native]) => {
  if (
    !ready ||
    native ||
    !['standards', 'units'].includes(id) ||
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
  if (!byId[id]) return
  selected.value = id
  drawerOpen.value = true
}
watch(
  () => props.initial,
  (id) => {
    if (id) openNode(id)
  },
  { immediate: true },
)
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
const statusText = (id: string) => {
  const status = statuses.value[id]
  if (inLoad.value) return '读取中'
  if (status?.count) return byId[id]?.builtin ? '系统内置' : '已配置'
  if (!props.native && ['standards', 'units', 'sets', 'brokers', 'outputs'].includes(id)) {
    const views = compatible.value?.byEntity[id]
    if (views?.some((v) => v.source === 'current')) return '未配置'
    return id === 'standards' || id === 'units' ? '可查内置字典' : '兼容视图'
  }
  return status?.missing.length && props.native ? '缺少上游' : '未配置'
}
</script>

<template>
  <el-card shadow="never" class="config-map">
    <template #header>
      <div class="map-head">
        <div class="map-title">
          <el-icon><Connection /></el-icon>
          <h2 class="app-panel-title">配置关系图</h2>
        </div>
        <div class="map-legend" aria-label="图例">
          <span><i class="dot ready-dot" />已配置 {{ configured }}/{{ entities.length }}</span>
          <span><i class="dot empty-dot" />未配置</span>
          <span><i class="dot blocked-dot" />缺少上游</span>
        </div>
      </div>
    </template>
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <div v-loading="inLoad" class="map-viewport" aria-label="基本配置实体关系图">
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
          <Handle id="up" type="target" :position="Position.Top" class="map-handle" />
          <Handle id="down" type="source" :position="Position.Bottom" class="map-handle" />
          <button
            type="button"
            class="map-node nodrag nopan"
            :class="[statuses[id]?.state ?? 'empty']"
            :aria-label="byId[id]?.title + '，' + statusText(id)"
            @click="openNode(id)"
          >
            <span class="node-heading"
              ><strong>{{ byId[id]?.title }}</strong>
              <span v-if="statuses[id]?.count && !byId[id]?.builtin" class="node-count">{{
                statuses[id]?.count
              }}</span>
              <el-icon v-else-if="statuses[id]?.count"><CircleCheck /></el-icon>
            </span>
            <span class="node-detail">{{ byId[id]?.detail }}</span>
            <span class="node-status"><i class="dot" />{{ statusText(id) }}</span>
          </button>
        </template>
      </VueFlow>
    </div>
    <div class="map-foot">箭头指向使用它的配置项；虚线表示成员选择或自动分组。</div>
  </el-card>
  <el-drawer
    v-model="drawerOpen"
    append-to-body
    modal-class="config-fast-drawer"
    size="min(820px, 100vw)"
    :title="activeEntity?.title ?? '配置'"
  >
    <template v-if="drawerOpen && activeEntity">
      <p class="entity-summary">{{ activeEntity.detail }}</p>
      <div
        v-if="native && scopeReady && currentStatus?.missing.length"
        class="dependency-callout"
        role="status"
      >
        <strong>请先配置</strong>
        <el-button
          v-for="id in currentStatus.missing"
          :key="id"
          link
          type="primary"
          @click="openNode(id)"
        >
          {{ byId[id]?.title }}<el-icon><Right /></el-icon>
        </el-button>
      </div>
      <p
        v-if="native && (selected === 'tables' || selected === 'pointGroups') && !totals.pt_point"
        class="app-caption"
      >
        可以先建立{{ activeEntity.title }}，创建
        <el-button link type="primary" @click="openNode('points')">测点</el-button
        >后再回来选择成员。
      </p>
      <p v-if="native && selected === 'groups' && !totals.dev_model" class="app-caption">
        新增<el-button link type="primary" @click="openNode('models')">设备型号</el-button
        >后，当前风场会自动新增机型组；也可在这里新增自定义组。
      </p>
      <el-skeleton v-if="!contentReady" :rows="3" animated />
      <NativeConfigTable
        v-else-if="native"
        :key="activeEntity.id"
        :tables="activeEntity.tables"
        guided
        :blocked="!scopeReady || !!currentStatus?.missing.length"
      />
      <ConfigDraftEditor
        v-else-if="fallback[selected]"
        :key="activeEntity.id"
        :farm="farm"
        :base="base"
        :tables="fallback[selected]"
        guided
        :drill-points="['sets', 'points', 'tables'].includes(selected)"
      />
      <el-empty
        v-else-if="selected === 'sets'"
        description="兼容配置不单独维护测点集；请在点表中查看其测点。"
        :image-size="56"
      />
      <CompatibleCatalogPanel
        v-else-if="compatibleViews"
        :key="activeEntity.id"
        :views="compatibleViews"
        :reference-status="['standards', 'units'].includes(selected) ? referenceStatus : ''"
      />
    </template>
  </el-drawer>
</template>

<style scoped>
.map-head,
.map-title,
.map-legend,
.map-legend > span,
.map-foot,
.node-heading,
.node-status {
  display: flex;
  align-items: center;
}
.map-head,
.map-foot {
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.map-title {
  gap: 8px;
}
.map-title .el-icon {
  color: var(--el-color-primary);
}
.map-legend {
  gap: 14px;
  flex-wrap: wrap;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.map-legend > span,
.node-status {
  gap: 6px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
  background: currentColor;
}
.ready-dot {
  color: var(--el-color-primary);
}
.empty-dot {
  color: var(--el-text-color-placeholder);
}
.blocked-dot {
  color: var(--el-color-warning);
}
.map-viewport {
  position: relative;
  height: clamp(390px, 58vh, 640px);
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  overflow: hidden;
  background: radial-gradient(circle, var(--el-border-color) 0.75px, transparent 0.9px) 0 0 / 18px
    18px var(--el-fill-color-extra-light);
}
.map-node {
  width: 185px;
  height: 92px;
  text-align: left;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 6px;
  padding: 9px 13px;
  font: inherit;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color);
  border-left: 3px solid var(--el-border-color-darker);
  border-radius: 8px;
  color: var(--el-text-color-secondary);
  cursor: pointer;
  pointer-events: auto;
}
.map-node.ready {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  border-left-color: var(--el-color-primary);
  color: var(--el-text-color-primary);
}
.map-node:hover,
.map-node:focus-visible {
  border-color: var(--el-color-primary);
  outline: 2px solid var(--el-color-primary-light-5);
}
.node-heading {
  width: 100%;
  justify-content: space-between;
  gap: 6px;
  font-size: 16px;
}
.node-count {
  font-size: 12px;
  border-radius: 10px;
  padding: 1px 7px;
  background: var(--el-color-primary-light-8);
  color: var(--el-color-primary);
}
.node-detail {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}
.node-status {
  font-size: 11px;
}
.ready .node-status {
  color: var(--el-color-primary);
}
.blocked .node-status {
  color: var(--el-color-warning);
}
.map-handle {
  opacity: 0;
  pointer-events: none;
}
.map-foot {
  margin-top: 9px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.entity-summary {
  margin-top: 0;
  color: var(--el-text-color-secondary);
}
.dependency-callout {
  display: flex;
  gap: 8px 12px;
  flex-wrap: wrap;
  align-items: center;
  padding: 8px 12px;
  margin-bottom: 12px;
  border-radius: 6px;
  background: var(--el-color-warning-light-9);
  font-size: 13px;
}
</style>
