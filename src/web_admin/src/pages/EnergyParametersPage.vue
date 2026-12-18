<script setup lang="ts">
import { useEditGuard } from '../composables/useEditGuard'
import { computed, ref } from 'vue'
import { feedback } from '../composables/feedback'

import { Document, Setting, Switch } from '@element-plus/icons-vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import ControlFlowCanvas from '../components/energy-parameters/ControlFlowCanvas.vue'
import ControlParameterEditor from '../components/energy-parameters/ControlParameterEditor.vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import {
  changed,
  contextFrom,
  contextKey,
  demoFleet,
  graph,
  groupChanges,
  isAllocation,
  isDeviceScoped,
  isEditable,
  materialize,
  modeOptions,
  nodeTitle,
  parameterFields,
  type Context,
  type Groups,
  type NodeId,
  type PanelId,
} from '../domain/energyParameterFlow'

const props = defineProps<{ farm: string; version?: string }>()
const baseVersion = props.version
const storageKey = JSON.stringify([
  'windhub.energy-parameter-flow.v2',
  WORKBENCH_MOCK,
  props.farm,
  baseVersion,
])
function readDraft(): Groups {
  if (!WORKBENCH_MOCK || !props.farm) return {}
  try {
    const data = JSON.parse(localStorage.getItem(storageKey) ?? '{}')
    if (!data || typeof data !== 'object' || Array.isArray(data)) return {}
    return Object.fromEntries(
      Object.entries(data).filter(
        ([key, group]) =>
          (key.startsWith('global:') ||
            graph.some(([id]) => key.startsWith(id + ':') && isEditable(id))) &&
          group &&
          typeof group === 'object' &&
          'values' in group,
      ),
    ) as Groups
  } catch {
    return {}
  }
}
const saved = ref<Groups>(readDraft())
const pending = ref<Groups>({})
const groups = computed(() => ({ ...saved.value, ...pending.value }))
const selections = ref<PanelId | 'compare'>('global')
const drawer = ref(false)
const editor = ref<InstanceType<typeof ControlParameterEditor>>()
const displayTitle = computed(() =>
  selections.value === 'compare' ? '变更对比' : nodeTitle(selections.value),
)
const changes = computed(() => groupChanges(groups.value))
const dirty = computed(() => new Set(Object.keys(pending.value).map((k) => contextFrom(k).id)))
const mayClose = useEditGuard('控制节点', () => drawer.value && !!editor.value?.dirty)
useEditGuard('控制参数草稿', () => dirty.value.size > 0)
async function closeEditor() {
  if (await mayClose()) drawer.value = false
}
const modified = computed(() => new Set(changes.value.map((row) => row.node)))
const summaries = computed<Partial<Record<NodeId, [string, string]>>>(() => {
  const result: Partial<Record<NodeId, [string, string]>> = {}
  for (const [id, , , , , label, defaultDetail] of graph) {
    if (!isEditable(id)) continue
    const changedContext = Object.keys(groups.value)
      .map(contextFrom)
      .find((c) => c.id === id)
    const c: Context = changedContext ?? {
      id,
      mode: modeOptions(id)[0],
      direction: isAllocation(id) ? 'up' : undefined,
      device: isDeviceScoped(id) ? demoFleet[0] : undefined,
    }
    const g = groups.value[contextKey(c)] ?? materialize(c)
    const specs = parameterFields(c, g.values)
    const algorithm = specs.find((f) => f.algorithm)
    const active = algorithm?.options?.find(([k]) => k === g.values[algorithm.key])?.[1] ?? label
    const numeric = specs.find((f) => typeof f.initial === 'number')
    const detail = numeric
      ? numeric.label + ' ' + String(g.values[numeric.key]) + ' ' + (numeric.unit ?? '')
      : g.order
        ? g.order.length + ' 台 · 先 ' + g.order[0]
        : g.bindings
          ? g.bindings.length + ' 个业务测点'
          : g.curve
            ? g.curve.length + ' 个曲线节点'
            : defaultDetail
    const scope = [
      c.mode,
      c.direction === 'up' ? '上调' : c.direction === 'down' ? '下调' : undefined,
    ]
      .filter(Boolean)
      .join(' · ')
    result[id] = [scope ? scope + ' · ' + active : active, detail.trim()]
  }
  return result
})
function open(id: PanelId | 'compare') {
  selections.value = id
  drawer.value = true
}
function stage(update: Groups) {
  const next = { ...pending.value }
  for (const [key, g] of Object.entries(update)) {
    const base = saved.value[key]
    if (changed(g, base, contextFrom(key))) next[key] = g
    else delete next[key]
  }
  pending.value = next
  drawer.value = false
}
function save() {
  if (!WORKBENCH_MOCK || !props.farm || !Object.keys(pending.value).length) return
  try {
    if (baseVersion !== props.version) {
      feedback.error('工作库版本已变化，请重新打开控制参数。')
      return
    }
    const next: Groups = {}
    for (const [key, g] of Object.entries(groups.value))
      if (changed(g, undefined, contextFrom(key))) next[key] = g
    localStorage.setItem(storageKey, JSON.stringify(next))
    saved.value = next
    pending.value = {}
    feedback.success('已保存当前风场的 Mock 草稿')
  } catch {
    feedback.error('草稿未保存：浏览器存储不可用')
  }
}
function pendingGroup(k: string) {
  return Object.prototype.hasOwnProperty.call(pending.value, k)
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact title="控制参数">
      <template v-if="WORKBENCH_MOCK && farm" #actions>
        <el-tag size="small" type="info" effect="plain">Mock 配置</el-tag>
        <el-button :icon="Setting" @click="open('global')"
          >全局参数<span v-if="dirty.has('global')" class="toolbar-dot" aria-label="未保存"
        /></el-button>
        <el-button :icon="Switch" @click="open('compare')">变更对比</el-button>
        <el-button type="primary" :icon="Document" :disabled="!dirty.size" @click="save"
          >保存草稿<span v-if="dirty.size" class="toolbar-number">{{ dirty.size }}</span></el-button
        >
      </template>
    </WorkbenchHeader>
    <WorkbenchConnection v-if="!WORKBENCH_MOCK" feature="控制参数" />
    <el-empty v-else-if="!farm" description="请先在基本配置中选择风场" />
    <ControlFlowCanvas
      v-else
      :dirty="dirty"
      :modified="modified"
      :summaries="summaries"
      @open="open"
    />
    <el-drawer
      v-if="WORKBENCH_MOCK && farm"
      v-model="drawer"
      :before-close="closeEditor"
      append-to-body
      destroy-on-close
      :title="displayTitle"
      size="min(760px, 100vw)"
      class="control-parameter-drawer"
    >
      <template v-if="selections === 'compare'">
        <p class="app-caption compare-note">
          对比 Mock 初始配置与当前草稿。未保存项须在页面右上角保存，才会在刷新后保留。
        </p>
        <el-empty v-if="!changes.length" description="草稿与初始配置相同" :image-size="72" />
        <el-table v-else :data="changes" size="small" aria-label="参数变更对比">
          <el-table-column prop="context" label="配置位置" min-width="140" />
          <el-table-column prop="field" label="参数" min-width="105" />
          <el-table-column prop="before" label="初始值" min-width="110" />
          <el-table-column prop="after" label="草稿值" min-width="110" />
          <el-table-column label="状态" width="84">
            <template #default="{ row }"
              ><el-tag
                :type="pendingGroup(row.key) ? 'warning' : 'info'"
                effect="plain"
                size="small"
                >{{ pendingGroup(row.key) ? '未保存' : '已保存' }}</el-tag
              ></template
            >
          </el-table-column>
        </el-table>
      </template>
      <ControlParameterEditor
        v-else-if="drawer"
        :key="selections"
        ref="editor"
        :id="selections"
        :groups="groups"
        @stage="stage"
        @cancel="closeEditor"
      />
      <template #footer>
        <template v-if="selections !== 'compare' && isEditable(selections)">
          <el-button @click="closeEditor">取消</el-button>
          <el-button type="primary" :disabled="!editor?.canSave" @click="editor?.save()"
            >应用修改</el-button
          >
        </template>
        <el-button v-else @click="closeEditor">关闭</el-button>
      </template>
    </el-drawer>
  </section>
</template>

<style scoped>
.toolbar-dot {
  width: 6px;
  height: 6px;
  border-radius: var(--app-radius-circle);
  margin-inline-start: var(--app-space-1);
  background: var(--el-color-warning);
}
.toolbar-number {
  margin-inline-start: var(--app-space-1);
  font-variant-numeric: tabular-nums;
}
.compare-note {
  margin-block-start: 0;
}
</style>
