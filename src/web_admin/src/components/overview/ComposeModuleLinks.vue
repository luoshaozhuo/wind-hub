<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  changeLink,
  currentPlanLinks,
  linkAvailable,
  peerName,
  planLinks,
  type DeploymentPlan,
  type PlanLink,
} from '../../domain/deploymentPlan'
const props = defineProps<{ role: string; plan: DeploymentPlan }>()
const emit = defineEmits<{ close: []; save: [links: string[]] }>()
const selected = ref([...props.plan.links])
const rows = computed(() => {
  const all = [
    ...planLinks.filter((link) => linkAvailable(link, props.plan.roles)),
    ...currentPlanLinks(props.plan).filter((link) => link.id.startsWith('configuration-')),
  ]
  return all
    .filter((link) => link.from === props.role || link.to === props.role)
    .map((link) => ({
      ...link,
      direction: link.to === props.role ? '上游' : '下游',
      peer: peerName(link.to === props.role ? link.from : link.to),
      disabled:
        !['gateway-g1', 'commander'].every((role) =>
          props.plan.roles.includes(role as 'gateway-g1' | 'commander'),
        ) && ['dcems-g1', 'g1-command'].includes(link.id),
    }))
})
function toggle(link: PlanLink, value: boolean) {
  selected.value = changeLink({ ...props.plan, links: selected.value }, link.id, value)
}
</script>
<template>
  <el-drawer
    :model-value="true"
    :title="'通信规划 · ' + role"
    append-to-body
    size="min(38rem, 100vw)"
    @update:model-value="emit('close')"
  >
    <p class="app-caption">连接变化只记入导出清单，不改变运行链路。固定依赖不可编辑。</p>
    <p v-if="role.startsWith('collector-')" class="app-caption">
      Collector 的上游固定为设备，输出固定走 NATS。
    </p>
    <el-table :data="rows" size="small" row-key="id" empty-text="暂无可用规划关系">
      <el-table-column prop="direction" label="方向" width="70" />
      <el-table-column prop="peer" label="对端" min-width="115" />
      <el-table-column prop="label" label="关系" min-width="130" />
      <el-table-column label="纳入计划" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.fixed" type="info" effect="plain">固定</el-tag>
          <el-switch
            v-else
            :model-value="selected.includes(row.id)"
            :disabled="row.disabled"
            :aria-label="row.peer + ' · ' + row.label"
            @update:model-value="toggle(row, $event === true)"
          />
        </template>
      </el-table-column>
    </el-table>
    <template #footer
      ><el-button @click="emit('close')">取消</el-button
      ><el-button type="primary" @click="emit('save', selected)">保存关系</el-button></template
    >
  </el-drawer>
</template>
