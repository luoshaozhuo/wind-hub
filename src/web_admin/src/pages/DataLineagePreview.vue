<script setup lang="ts">
import { computed } from 'vue'
import { readCompose } from '../domain/composeDeployment'
import { planLinks, peerName } from '../domain/deploymentPlan'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ siteId: string; seeded: boolean }>()
const config = useConfigStore()
const tasks = computed(() =>
  !props.seeded
    ? []
    : config.tasks.map((t) => ({
        id: t.task_id,
        source: t.device || (t.device_group ? '设备组 ' + t.device_group : '—'),
        points: t.point_group || '—',
        delivery: t.sinks.join('、') || '未配置分发',
      })),
)
const links = computed(() => {
  if (!props.siteId) return []
  const compose = readCompose(props.seeded ? '' : props.siteId)
  const list = compose.doc['x-wind-hub-links']
  if (!Array.isArray(list)) return []
  return planLinks
    .filter((l) => list.includes(l.id) && !l.label.startsWith('控制'))
    .map((l) => ({ from: peerName(l.from), to: peerName(l.to), relation: l.label }))
})
</script>
<template>
  <div class="workbench-stack">
    <WorkbenchPanel
      compact
      title="采集到分发"
      description="按当前风场的任务配置追溯设备、测点组与分发目标，不代表实际数据已到达。"
    >
      <el-table :data="tasks" size="small" empty-text="当前风场暂无采集血缘">
        <el-table-column label="来源" prop="source" min-width="135" />
        <el-table-column label="测点组" prop="points" min-width="110" />
        <el-table-column label="采集任务" prop="id" min-width="135" />
        <el-table-column label="分发目标" prop="delivery" min-width="140" />
      </el-table>
    </WorkbenchPanel>
    <WorkbenchPanel
      compact
      title="已配置的服务数据流"
      description="从已保存的业务链路读取；控制流不计入数据血缘。"
    >
      <el-table :data="links" size="small" empty-text="当前风场暂无已保存的数据连接">
        <el-table-column label="上游" prop="from" min-width="125" />
        <el-table-column label="下游" prop="to" min-width="125" />
        <el-table-column label="关系" prop="relation" min-width="150" />
      </el-table>
    </WorkbenchPanel>
  </div>
</template>
