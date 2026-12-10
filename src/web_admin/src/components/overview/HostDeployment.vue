<script setup lang="ts">
import { ArrowRight, Box, Monitor } from '@element-plus/icons-vue'
import { runtimeLabel, type Overview, type Selection } from '../../domain/overview'
defineProps<{ data: Overview; selection: Selection | null }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
const metrics = [
  ['cpu', 'CPU'],
  ['memory', '内存'],
  ['disk', '磁盘'],
] as const
</script>

<template>
  <div class="overview-hosts">
    <el-card
      v-for="host in data.hosts"
      :key="host.id"
      shadow="never"
      :class="{ 'host-selected': selection?.id === host.id }"
    >
      <template #header>
        <button
          class="overview-host-button"
          type="button"
          :aria-label="`查看主机 ${host.id}`"
          @click="emit('select', { kind: 'host', id: host.id })"
        >
          <el-icon><Monitor /></el-icon>
          <strong>{{ host.id }}</strong>
          <span>{{ host.role }}</span>
          <span class="overview-secondary"
            >{{ host.address }} · {{ new Date(host.sampledAt).toLocaleTimeString() }}</span
          >
          <el-icon class="overview-chevron"><ArrowRight /></el-icon>
        </button>
      </template>
      <div class="overview-gauges">
        <div v-for="[key, label] in metrics" :key="key">
          <el-progress
            type="dashboard"
            :width="102"
            :stroke-width="8"
            :percentage="host.usage[key]"
            :aria-label="label"
          />
          <span>{{ label }}</span>
        </div>
      </div>
      <div class="overview-units">
        <button
          v-for="unit in data.units.filter((item) => item.hostId === host.id)"
          :key="unit.id"
          type="button"
          class="overview-unit"
          :class="{ 'is-selected': selection?.id === unit.id }"
          :aria-label="`查看模块 ${unit.title}`"
          @click="emit('select', { kind: 'unit', id: unit.id })"
        >
          <span class="overview-node-title"
            ><el-icon><Box /></el-icon>{{ unit.title }}</span
          >
          <span class="overview-unit-note"
            ><i :class="`state-${unit.runtime}`" />{{ runtimeLabel[unit.runtime]
            }}<small v-if="!unit.manageable">只读</small></span
          >
          <span v-if="unit.runtime !== 'not-installed'" class="overview-secondary"
            >{{ unit.hostname }} · {{ unit.networks[0]?.address ?? '未知' }}</span
          >
        </button>
      </div>
    </el-card>
  </div>
</template>
