<script setup lang="ts">
import { computed } from 'vue'
import { currentPlanLinks, peerName, type DeploymentPlan } from '../../domain/deploymentPlan'

import type { Compose } from '../../domain/composeDeployment'
import type { Unit } from '../../domain/overview'
import { instanceIdentity, linkBindings } from '../../domain/topologyPlan'

const props = defineProps<{
  role: string
  plan: DeploymentPlan
  compose: Compose
  unit?: Unit
  units: Unit[]
}>()
const bindings = computed(() => linkBindings(props.compose))
function bindingFor(key: string) {
  return bindings.value[key] as { from?: string; to?: string } | undefined
}
const rows = computed(() =>
  currentPlanLinks(props.plan)
    .filter((link) => link.from === props.role || link.to === props.role)
    .flatMap((link) => {
      const incoming = link.to === props.role
      const binding = bindingFor(link.id)
      const own = binding?.[incoming ? 'to' : 'from']
      if (own && (!props.unit || own !== instanceIdentity(props.unit, props.compose))) return []
      const peerId = incoming ? link.from : link.to
      const key = binding?.[incoming ? 'from' : 'to']
      const peer =
        key &&
        props.units.find(
          (unit) =>
            unit.runtime !== 'not-installed' && instanceIdentity(unit, props.compose) === key,
        )
      const name = peer
        ? peer.title + ' · ' + peer.hostId + ' / ' + peer.hostname
        : peerName(peerId) + (key && key !== peerId ? '（实例待确认）' : '')
      return [{ ...link, direction: incoming ? '上游' : '下游', peer: name }]
    }),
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
