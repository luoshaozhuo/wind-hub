<script setup lang="ts">
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
defineProps<{ kind: 'analysis' | 'simulation' }>()
defineEmits<{ explore: [] }>()
</script>
<template>
  <div class="workbench-stack">
    <WorkbenchHeader
      v-if="kind === 'analysis'"
      title="交互式分析方法"
      description="先建立数据查询与预览，再扩展分析工具。"
    />
    <WorkbenchHeader v-else title="仿真与建模" description="集成化 UI 的仿真工作区入口。" />
    <div v-if="kind === 'analysis'" class="workbench-grid">
      <WorkbenchPanel title="时域" description="已支持时序样本趋势与表格预览。"
        ><el-button @click="$emit('explore')">进入数据查询</el-button></WorkbenchPanel
      >
      <WorkbenchPanel title="频域" description="频谱分析"
        ><el-tag type="info">规划中</el-tag></WorkbenchPanel
      >
      <WorkbenchPanel title="时频域" description="时间与频率联合分析"
        ><el-tag type="info">规划中</el-tag></WorkbenchPanel
      >
    </div>
    <WorkbenchPanel v-else title="仿真工作区"
      ><el-empty description="本版预留入口，尚未接入模型和仿真运行。"
    /></WorkbenchPanel>
  </div>
</template>
