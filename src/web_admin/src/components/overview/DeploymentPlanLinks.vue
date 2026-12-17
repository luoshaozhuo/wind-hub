<script setup lang="ts">
import { computed } from 'vue'
import { currentPlanLinks, peerName, type DeploymentPlan } from '../../domain/deploymentPlan'

const props = defineProps<{ plan: DeploymentPlan }>()
const rows = computed(() =>
  currentPlanLinks(props.plan).map((link) => ({
    ...link,
    upstream: peerName(link.from),
    downstream: peerName(link.to),
  })),
)
</script>

<template>
  <el-card shadow="never">
    <el-collapse>
      <el-collapse-item title="查看计划中的通信关系" name="planned">
        <p class="app-caption">这里显示部署计划，不代表下方通信图中的实际检测结果。</p>
        <el-table
          :data="rows"
          row-key="id"
          size="small"
          aria-label="计划通信关系"
          empty-text="计划未包含任何模块"
        >
          <el-table-column prop="upstream" label="上游" min-width="155" />
          <el-table-column prop="downstream" label="下游" min-width="155" />
          <el-table-column prop="label" label="关系" min-width="135" />
          <el-table-column label="约束" width="93">
            <template #default="{ row }">{{ row.fixed ? '固定关系' : '可选关系' }}</template>
          </el-table-column>
        </el-table>
      </el-collapse-item>
    </el-collapse>
  </el-card>
</template>
