<script setup lang="ts">
import { draftGain } from '../domain/trialResponse'
import { useSession } from '../stores/session'
import { hashKey, useQuery, useQueryClient } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import { useEditGuard } from '../composables/useEditGuard'
import { computed, ref } from 'vue'
import { feedback } from '../composables/feedback'

import { Document, Setting, Switch } from '@element-plus/icons-vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import ControlFlowCanvas from '../components/energy-parameters/ControlFlowCanvas.vue'
import ControlParameterEditor from '../components/energy-parameters/ControlParameterEditor.vue'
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
const account = useSession()
const baseVersion = props.version
const candidate = computed(() =>
  draftGain.value?.farm === props.farm && draftGain.value.owner === account.current?.id
    ? draftGain.value
    : undefined,
)
function importGain() {
  const gain = candidate.value
  if (!gain || gain.hash !== baseVersion || !saved.value) return
  const context: Context = { id: 'p-controller', mode: 'AGC' }
  const key = contextKey(context)
  const original = groups.value[key] ?? materialize(context)
  const law = original.values.law === 'direct' ? 'P' : original.values.law
  stage({
    [key]: materialize(context, {
      ...original,
      values: { ...original.values, law, kp: gain.value },
    }),
  })
  draftGain.value = undefined
  open('compare')
}
const scope = { farm_id: props.farm, base_digest: baseVersion ?? 'demo' }
type Draft = typeof scope & { revision: number; groups: Groups }
const readDraft = async (signal?: AbortSignal) => {
  const result = await resource<Draft>(
    'energy/draft?' + new URLSearchParams(scope),
    undefined,
    signal,
  )
  if (
    result.farm_id !== scope.farm_id ||
    result.base_digest !== scope.base_digest ||
    !Number.isSafeInteger(result.revision) ||
    result.revision < 0 ||
    !result.groups
  )
    throw Error('草稿与当前风场或工作库版本不匹配。')
  return result
}
const cache = useQueryClient()
const draftKey = ['energy-draft', scope, account.current?.id]
const {
  data: draft,
  isLoading,
  error,
  refetch,
} = useQuery({
  queryKey: draftKey,
  queryFn: ({ signal }) => readDraft(signal),
  enabled: !!props.farm,
  retry: false,
  staleTime: Infinity,
  gcTime: 0,
})
const saved = computed(() => draft.value?.groups)
const saving = ref(false)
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
  if (saving.value) return
  selections.value = id
  drawer.value = true
}
function stage(update: Groups) {
  const next = { ...pending.value }
  for (const [key, g] of Object.entries(update)) {
    const base = saved.value?.[key]
    if (changed(g, base, contextFrom(key))) next[key] = g
    else delete next[key]
  }
  pending.value = next
  drawer.value = false
}
async function save() {
  if (saving.value || !saved.value || !props.farm || !Object.keys(pending.value).length) return
  try {
    if (baseVersion !== props.version) {
      feedback.error('工作库版本已变化，请重新打开控制参数。')
      return
    }
    const next: Groups = {}
    for (const [key, g] of Object.entries(groups.value))
      if (changed(g, undefined, contextFrom(key))) next[key] = g
    saving.value = true
    const revision = draft.value!.revision
    const receipt = await resource<Draft>('energy/draft', { ...scope, revision, groups: next })
    const check = await readDraft()
    if (
      receipt.farm_id !== scope.farm_id ||
      receipt.base_digest !== scope.base_digest ||
      receipt.revision !== revision + 1 ||
      check.revision !== receipt.revision ||
      hashKey([check.groups]) !== hashKey([next]) ||
      props.version !== baseVersion
    ) {
      feedback.error('草稿回读与提交内容不一致，请核对后重新打开。')
      return
    }
    cache.setQueryData(draftKey, check)
    pending.value = {}
    feedback.success('已保存当前风场的草稿')
  } catch (e) {
    feedback.error(e instanceof Error ? e.message : '草稿未保存')
  } finally {
    saving.value = false
  }
}
function pendingGroup(k: string) {
  return Object.prototype.hasOwnProperty.call(pending.value, k)
}
</script>

<template>
  <section class="workbench-stack admin-compact-stack">
    <div v-if="candidate" class="app-actions">
      <span
        >AGC 比例增益候选 {{ candidate.value }} ·
        {{
          candidate.hash === baseVersion
            ? '直接控制将切换至 P 控制，应用后请核对差异。'
            : '版本不一致，禁止应用。'
        }}</span
      >
      <el-button :disabled="candidate.hash !== baseVersion || !saved" @click="importGain"
        >应用至未保存草稿</el-button
      >
      <el-button @click="draftGain = undefined">放弃</el-button>
    </div>
    <WorkbenchHeader compact title="控制参数">
      <template v-if="saved && farm" #actions>
        <el-button :icon="Setting" @click="open('global')"
          >全局参数<span v-if="dirty.has('global')" class="toolbar-dot" aria-label="未保存"
        /></el-button>
        <el-button :icon="Switch" @click="open('compare')">变更对比</el-button>
        <el-button
          type="primary"
          :icon="Document"
          :disabled="!dirty.size || account.current?.role === '只读用户'"
          :loading="saving"
          @click="save"
          >保存草稿<span v-if="dirty.size" class="toolbar-number">{{ dirty.size }}</span></el-button
        >
      </template>
    </WorkbenchHeader>
    <el-skeleton v-if="isLoading" animated />
    <el-result v-else-if="error" icon="error" :title="error.message"
      ><template #extra><el-button @click="refetch()">重试</el-button></template></el-result
    >
    <el-empty v-else-if="!farm" description="请先在基本配置中选择风场" />
    <ControlFlowCanvas
      v-else
      :dirty="dirty"
      :modified="modified"
      :summaries="summaries"
      @open="open"
    />
    <el-drawer
      v-if="saved && farm"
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
          对比初始配置与当前草稿。未保存项须在页面右上角保存，才会在刷新后保留。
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
