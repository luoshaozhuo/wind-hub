<script setup lang="ts">
import { computed, ref } from 'vue'
import { Plus } from '@element-plus/icons-vue'
import WorkbenchPanel from '../workbench/WorkbenchPanel.vue'
import HostDeployment from './HostDeployment.vue'
import {
  candidateError,
  changeLink,
  currentPlanLinks,
  deploymentHost,
  deploymentRoles,
  linkAvailable,
  peerName,
  planLinks,
  trimPlanLinks,
  validateDeployment,
  type DeploymentDraft,
  type DeploymentPlan,
  type DeploymentRole,
  type PeerId,
  type PlanLink,
} from '../../domain/deploymentPlan'
import type { Overview, Selection } from '../../domain/overview'

const props = defineProps<{
  modelValue: DeploymentDraft
  data: Overview
  selection: Selection | null
  busy: boolean
}>()
const emit = defineEmits<{
  'update:modelValue': [draft: DeploymentDraft]
  select: [selection: Selection]
}>()
const addOpen = ref(false)
const hostName = ref('')
const hostIp = ref('')
const error = ref('')
const editorOpen = ref(false)
const draft = ref<DeploymentPlan>({ roles: [], links: [] })
const focus = ref<PeerId>('collector-realtime')
const issues = computed(() => validateDeployment(draft.value))
const collector = computed(
  () => focus.value === 'collector-realtime' || focus.value === 'collector-reliable',
)
const peerOptions = computed(() => [
  ...deploymentRoles.filter(([role]) => draft.value.roles.includes(role)),
  ...(['configuration', 'nats', 'kafka', 'redis', 'tdengine'] as const).map(
    (id) => [id, peerName(id)] as const,
  ),
])
const linksForModule = computed(() => {
  const derivedLinks = currentPlanLinks(draft.value).filter(({ id }) =>
    id.startsWith('configuration-'),
  )
  return [...planLinks.filter((link) => linkAvailable(link, draft.value.roles)), ...derivedLinks]
    .filter(({ from, to }) => from === focus.value || to === focus.value)
    .map((row) => ({
      ...row,
      direction: row.to === focus.value ? '上游' : '下游',
      peer: peerName(row.to === focus.value ? row.from : row.to),
      editable:
        !row.fixed &&
        (!['dcems-g1', 'g1-command'].includes(row.id) || draft.value.roles.includes('commander')),
    }))
})
function openHost() {
  hostName.value = ''
  hostIp.value = ''
  error.value = ''
  addOpen.value = true
}
function register() {
  const host = { hostname: hostName.value.trim().toLowerCase(), address: hostIp.value.trim() }
  error.value = candidateError(host, [deploymentHost, ...props.modelValue.registered])
  if (error.value) return
  emit('update:modelValue', {
    ...props.modelValue,
    registered: [...props.modelValue.registered, host],
  })
  addOpen.value = false
}
function openPlan(id?: string) {
  if (props.busy) return
  const model = props.modelValue.plan
  draft.value = { roles: [...model.roles], links: [...model.links] }
  focus.value =
    peerOptions.value.find(([key]) => key === id)?.[0] ??
    peerOptions.value[0]?.[0] ??
    'configuration'
  editorOpen.value = true
}
function setRoles(roles: DeploymentRole[]) {
  draft.value = { roles, links: trimPlanLinks({ roles, links: draft.value.links }) }
  if (!peerOptions.value.some(([id]) => id === focus.value))
    focus.value = peerOptions.value[0]?.[0] ?? 'configuration'
}
function setLink(row: PlanLink, enabled: boolean) {
  if (!row.fixed) draft.value.links = changeLink(draft.value, row.id, enabled)
}
function savePlan() {
  if (issues.value.length || props.busy) return
  emit('update:modelValue', {
    ...props.modelValue,
    plan: { roles: [...draft.value.roles], links: [...draft.value.links] },
  })
  editorOpen.value = false
}
defineExpose({ openPlan })
</script>

<template>
  <div class="workbench-stack">
    <div class="planner-toolbar">
      <div class="app-actions">
        <el-tag type="info" effect="plain">单机部署</el-tag>
        <span class="app-caption"
          >运行模块只归属 {{ deploymentHost.hostname }}，登记其他主机不启动部署。</span
        >
      </div>
      <el-button :icon="Plus" @click="openHost">添加主机</el-button>
    </div>
    <HostDeployment
      :data="data"
      :selection="selection"
      :plan-roles="modelValue.plan.roles"
      @select="emit('select', $event)"
    >
      <template #host-actions>
        <el-button size="small" :disabled="busy" @click="openPlan()">编辑部署计划</el-button>
      </template>
    </HostDeployment>
    <WorkbenchPanel
      v-if="modelValue.registered.length"
      compact
      title="已登记主机"
      description="不参与当前单机部署，未采集运行或通信数据。"
    >
      <el-table
        :data="modelValue.registered"
        row-key="hostname"
        size="small"
        aria-label="已登记主机"
      >
        <el-table-column prop="hostname" label="主机名" min-width="125" />
        <el-table-column prop="address" label="管理 IP" min-width="135" />
        <el-table-column label="部署状态" width="115">
          <template #default><el-tag type="info" effect="plain">未部署</el-tag></template>
        </el-table-column>
      </el-table>
    </WorkbenchPanel>
    <el-dialog v-model="addOpen" append-to-body title="添加主机" width="min(28rem, 94vw)">
      <el-form label-position="top" @submit.prevent="register">
        <p class="app-caption">仅登记备用主机，不测试连通性、不分配模块。</p>
        <el-form-item label="主机名"
          ><el-input v-model="hostName" maxlength="63" placeholder="host-03"
        /></el-form-item>
        <el-form-item label="管理 IPv4"
          ><el-input v-model="hostIp" maxlength="15" placeholder="192.0.2.30"
        /></el-form-item>
        <el-alert v-if="error" :title="error" type="warning" show-icon :closable="false" />
        <div class="planner-footer">
          <el-button @click="addOpen = false">取消</el-button>
          <el-button type="primary" native-type="submit">登记主机</el-button>
        </div>
      </el-form>
    </el-dialog>
    <el-drawer v-model="editorOpen" append-to-body title="编辑部署计划" size="min(42rem, 100vw)">
      <div class="workbench-stack">
        <el-alert
          :title="deploymentHost.hostname + ' · 单机部署计划'"
          description="每个 Compose 角色最多一个实例。保存仅更新 Mock 计划，不改变当前运行状态。"
          type="info"
          show-icon
          :closable="false"
        />
        <WorkbenchPanel
          compact
          title="01 部署模块"
          description="实时／可靠 Collector 与 G1／G2 分别占独立角色。配置服务和中间件由基础设施单独管理。"
        >
          <el-checkbox-group
            :model-value="draft.roles"
            class="planner-modules"
            @update:model-value="setRoles($event as DeploymentRole[])"
          >
            <el-checkbox v-for="[id, label] in deploymentRoles" :key="id" :value="id">{{
              label
            }}</el-checkbox>
          </el-checkbox-group>
        </WorkbenchPanel>
        <WorkbenchPanel
          compact
          title="02 通信上下游"
          description="同一条连接两端同步。固定关系不可改；可选项只显示设计允许且已纳入计划的对端。"
        >
          <div class="workbench-stack">
            <el-select v-model="focus" aria-label="选择模块查看上下游">
              <el-option v-for="[id, label] in peerOptions" :key="id" :value="id" :label="label" />
            </el-select>
            <p v-if="collector" class="app-caption">
              Collector 上游固定为设备，Gateway G2 仿真器也作为设备接入；模块输出固定走 NATS。
            </p>
            <p v-else-if="focus === 'gateway-g1' || focus === 'gateway-g2'" class="app-caption">
              {{
                focus === 'gateway-g1'
                  ? 'G1 固定使用厂站网 plant_control；DCEMS 控制两段联动。'
                  : 'G2 固定使用设备网 device_field；用于仿真协议设备接入。'
              }}
            </p>
            <p v-else-if="focus === 'storage'" class="app-caption">
              Storage 固定消费 Kafka 并写入 TDengine，不能直接接入 Sink。
            </p>
            <el-table
              :data="linksForModule"
              row-key="id"
              size="small"
              aria-label="模块通信上下游"
              empty-text="计划内没有对应连接"
            >
              <el-table-column prop="direction" label="方向" width="66" />
              <el-table-column prop="peer" label="对端" min-width="116" />
              <el-table-column prop="label" label="关系" min-width="135" />
              <el-table-column label="纳入计划" width="103">
                <template #default="{ row }">
                  <el-tag v-if="row.fixed" type="info" effect="plain">固定</el-tag>
                  <el-switch
                    v-else
                    :model-value="draft.links.includes(row.id)"
                    :disabled="!row.editable"
                    :aria-label="row.peer + ' · ' + row.label"
                    @update:model-value="setLink(row, $event === true)"
                  />
                </template>
              </el-table-column>
            </el-table>
          </div>
        </WorkbenchPanel>
        <el-alert
          v-for="issue in issues"
          :key="issue"
          :title="issue"
          type="warning"
          :closable="false"
          show-icon
        />
      </div>
      <template #footer>
        <div class="planner-footer">
          <el-button @click="editorOpen = false">取消</el-button>
          <el-button type="primary" :disabled="!!issues.length || busy" @click="savePlan"
            >保存计划</el-button
          >
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.planner-toolbar,
.planner-footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  justify-content: space-between;
}
.planner-footer {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
.planner-modules {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  gap: var(--app-space-1) var(--app-space-2);
}
</style>
