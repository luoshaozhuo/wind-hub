<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { peerName, type DeploymentPlan, type PeerId } from '../../domain/deploymentPlan'
import type { Compose } from '../../domain/composeDeployment'
import type { Unit } from '../../domain/overview'
import {
  editableLinks,
  editTopologyLink,
  instanceIdentity,
  linkBindings,
  topologyInstances,
  topologyRole,
} from '../../domain/topologyPlan'

const props = defineProps<{
  compose: Compose
  plan: DeploymentPlan
  units: Unit[]
  focus?: Unit
  initialRoute?: string
}>()
const emit = defineEmits<{ save: [compose: Compose, target: string]; cancel: [] }>()
const route = ref('')
const from = ref('')
const to = ref('')
const enabled = ref(false)
const error = ref('')
const choices = (role: PeerId) =>
  topologyInstances(role, props.units, props.compose).map((unit) => ({
    value: instanceIdentity(unit, props.compose),
    label: unit.title + ' · ' + unit.hostId + ' / ' + unit.hostname,
  }))
const links = computed(() =>
  editableLinks.filter(
    (link) =>
      choices(link.from).length > 0 &&
      choices(link.to).length > 0 &&
      (!props.focus ||
        [link.from, link.to].some((role) => topologyRole(props.focus!, props.compose) === role)),
  ),
)
const link = computed(() => links.value.find((entry) => entry.id === route.value))
const fromChoices = computed(() => (link.value ? choices(link.value.from) : []))
const toChoices = computed(() => (link.value ? choices(link.value.to) : []))
function initialize() {
  const current = link.value
  if (!current) return
  const binding = linkBindings(props.compose)[route.value] as
    { from?: string; to?: string } | undefined
  const focused = props.focus ? instanceIdentity(props.focus, props.compose) : ''
  const select = (list: { value: string }[], previous = '') =>
    list.find(({ value }) => value === focused)?.value ??
    list.find(({ value }) => value === previous)?.value ??
    (previous ? '' : (list[0]?.value ?? ''))
  from.value = select(fromChoices.value, binding?.from)
  to.value = select(toChoices.value, binding?.to)
  enabled.value = props.plan.links.includes(route.value)
  error.value = ''
}
watch(route, initialize)
watch(
  [
    () => props.focus?.id,
    () => props.initialRoute,
    () => links.value.map(({ id }) => id).join(','),
  ],
  () => {
    route.value =
      links.value.find(({ id }) => id === props.initialRoute)?.id ?? links.value[0]?.id ?? ''
    initialize()
  },
  { immediate: true },
)
function save() {
  if (!link.value) return
  try {
    const result = editTopologyLink(
      props.compose,
      props.plan,
      props.units,
      route.value,
      enabled.value,
      from.value,
      to.value,
    )
    emit('save', result, peerName(link.value.from) + ' → ' + peerName(link.value.to))
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '无法保存连接配置。'
  }
}
</script>

<template>
  <div class="topology-editor" aria-label="通信图连接编辑">
    <p class="app-caption">
      仅保存到当前 Mock Compose，不改变实际运行链路或下方检测结果。固定关系不可编辑。
    </p>
    <el-empty v-if="!links.length" description="当前没有可编辑的已安装模块连接" :image-size="40" />
    <el-form v-else label-position="top" @submit.prevent="save">
      <div class="topology-editor-fields">
        <el-form-item label="连接类型">
          <el-select v-model="route" aria-label="连接类型">
            <el-option
              v-for="item in links"
              :key="item.id"
              :value="item.id"
              :label="`${peerName(item.from)} → ${peerName(item.to)} · ${item.label}`"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="上游实例">
          <el-select v-model="from" aria-label="上游实例" placeholder="请选择已安装实例">
            <el-option v-for="item in fromChoices" :key="item.value" v-bind="item" />
          </el-select>
        </el-form-item>
        <el-form-item label="下游实例">
          <el-select v-model="to" aria-label="下游实例" placeholder="请选择已安装实例">
            <el-option v-for="item in toChoices" :key="item.value" v-bind="item" />
          </el-select>
        </el-form-item>
      </div>
      <p v-if="route === 'g1-command'" class="app-caption">
        同时更新 DCEMS → Gateway G1，保持控制链完整。
      </p>
      <el-alert v-if="error" :title="error" type="warning" :closable="false" show-icon />
      <div class="topology-editor-actions">
        <el-switch v-model="enabled" active-text="纳入 Mock Compose" />
        <el-button @click="emit('cancel')">取消</el-button>
        <el-button type="primary" native-type="submit" :disabled="!from || !to">保存连接</el-button>
      </div>
    </el-form>
  </div>
</template>

<style scoped>
.topology-editor {
  border-block-end: var(--app-line-thin) var(--app-border);
  padding-block-end: var(--app-space-3);
}
.topology-editor-fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
  gap: var(--app-space-2);
}
.topology-editor-actions {
  display: flex;
  gap: var(--app-space-2);
  align-items: center;
  flex-wrap: wrap;
}
.topology-editor-actions .el-switch {
  margin-inline-end: auto;
}
</style>
