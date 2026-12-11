<script setup lang="ts">
import { computed, ref } from 'vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import type { PageId } from '../domain/workspaces'
const emit = defineEmits<{ navigate: [page: PageId] }>()
const stages = [
  {
    title: '数据接入',
    module: 'Collector',
    transport: '设备协议 → 采样批次',
    detail: '配置接入设备和测点，启动采集任务，经 NATS 发布至 Sink。',
    links: [
      ['Devices', '接入设备'],
      ['Points', '测点配置'],
      ['Tasks', '采集任务'],
    ],
  },
  {
    title: '数据分发',
    module: 'Sink',
    transport: 'NATS → Kafka 等目标',
    detail: '消费采样批次，按分发任务将数据投递至目标。落库路径使用 Kafka 设备级记录。',
    links: [['Sinks', '分发任务']],
  },
  {
    title: '数据落库',
    module: 'Storage',
    transport: 'Kafka → TDengine',
    detail: '消费 Kafka 数据，批量写入 TDengine 宽表并确认 offset。可观察消费积压和阻塞。',
    links: [['Storage', '落库状态']],
  },
] as const
const selected = ref(0)
const stage = computed(() => stages[selected.value] ?? stages[0])
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader
      title="数据治理"
      description="从设备接入到分发和落库。选择一个环节查看职责并进入管理页面。"
    />
    <WorkbenchPanel
      title="接入 → 分发 → 落库"
      description="Collector → NATS → Sink → Kafka → Storage → TDengine"
    >
      <div class="workbench-stack">
        <el-steps :active="selected" simple finish-status="wait">
          <el-step v-for="node in stages" :key="node.module" :title="node.module" />
        </el-steps>
        <div class="workbench-step-buttons" aria-label="选择链路节点">
          <el-button
            v-for="(node, index) in stages"
            :key="node.module"
            :type="selected === index ? 'primary' : 'default'"
            :aria-pressed="selected === index"
            @click="selected = index"
            >{{ node.title }}</el-button
          >
        </div>
      </div>
    </WorkbenchPanel>
    <WorkbenchPanel :title="`${stage.title} · ${stage.module}`" :description="stage.transport">
      <p>{{ stage.detail }}</p>
      <div class="workbench-actions" style="justify-content: start">
        <el-button v-for="[key, label] in stage.links" :key="key" @click="emit('navigate', key)">{{
          label
        }}</el-button>
      </div>
    </WorkbenchPanel>
  </div>
</template>
