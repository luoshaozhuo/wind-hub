<script setup lang="ts">
import { computed } from 'vue'
import { currentPlanLinks, peerName, type DeploymentPlan } from '../../domain/deploymentPlan'

const props = defineProps<{ role: string; plan: DeploymentPlan }>()
const rows = computed(() =>
  currentPlanLinks(props.plan)
    .filter((link) => link.from === props.role || link.to === props.role)
    .map((link) => ({
      ...link,
      direction: link.to === props.role ? '上游' : '下游',
      peer: peerName(link.to === props.role ? link.from : link.to),
    })),
)
</script>
<template>
  <el-table
    :data="rows"
    size="small"
    row-key="id"
    empty-text="暂无上下游信息"
    aria-label="通信上下游"
  >
    <el-table-column prop="direction" label="方向" width="70" />
    <el-table-column prop="peer" label="对端" min-width="115" />
    <el-table-column prop="label" label="关系" min-width="130" />
  </el-table>
</template>
