<script setup lang="ts">
import { ref } from 'vue'
import { feedback } from '../../composables/feedback'
import { definitions, type Compose } from '../../domain/composeDeployment'

const props = defineProps<{
  name: string
  plan: Compose
  save: (plan: Compose, action: string, target: string) => Promise<void>
}>()
const emit = defineEmits<{ close: [] }>()
const original = definitions(props.plan)[props.name]!
const restart = ref(String(original.restart ?? 'always'))
const cpus = ref(String(original.cpus ?? ''))
const memory = ref(String(original.mem_limit ?? ''))
const network = ref(String(original.network_mode ?? ''))
const lines = (v: unknown) =>
  Array.isArray(v) && v.every((x) => typeof x === 'string') ? v.join('\n') : ''
const ports = ref(lines(original.ports))
const volumes = ref(lines(original.volumes))
const complex = (v: unknown) =>
  v !== undefined && (!Array.isArray(v) || v.some((x) => typeof x !== 'string'))
const busy = ref(false)
const list = (v: string) =>
  v
    .split('\n')
    .map((x) => x.trim())
    .filter(Boolean)
async function apply() {
  if (busy.value) return
  busy.value = true
  try {
    const def = { ...original, restart: restart.value } as Record<string, unknown>
    if (cpus.value && !/^(?:\d+)(?:\.\d{1,3})?$/.test(cpus.value))
      throw Error('CPU 核数最多保留三位小数。')
    if (cpus.value && (!(Number(cpus.value) > 0) || !Number.isFinite(Number(cpus.value))))
      throw Error('CPU 核数必须大于零。')
    if (memory.value && !/^[1-9]\d*[kmg]b?$/i.test(memory.value))
      throw Error('内存额度示例 512m 或 2g。')
    for (const [key, value] of Object.entries({
      cpus: cpus.value ? Number(cpus.value) : '',
      mem_limit: memory.value,
      network_mode: network.value,
    })) {
      if (value === '') delete def[key]
      else def[key] = value
    }
    if (!complex(original.ports) && ports.value !== lines(original.ports)) {
      const seen = new Set<string>()
      const entries = list(ports.value)
      for (const port of entries) {
        const pair = port.split(':')
        if (
          pair.length !== 2 ||
          pair.some((n) => !/^[1-9]\d{0,4}$/.test(n) || Number(n) > 65535) ||
          seen.has(pair[0]!)
        )
          throw Error('端口应为 1–65535，同一主机端口不能重复。')
        seen.add(pair[0]!)
      }
      if (entries.length) def.ports = entries
      else delete def.ports
    }
    if (network.value && def.ports) throw Error('使用 host 或 none 网络时请清空端口映射。')
    if (!complex(original.volumes) && volumes.value !== lines(original.volumes)) {
      const entries = list(volumes.value)
      if (entries.some((v) => !/^\/[^:\s]+:\/[^:\s]+(?::r[ow])?$/.test(v)))
        throw Error('请填写宿主机绝对路径和容器绝对路径。')
      if (entries.length) def.volumes = entries
      else delete def.volumes
    }
    await props.save(
      {
        ...props.plan,
        doc: { ...props.plan.doc, services: { ...definitions(props.plan), [props.name]: def } },
      },
      '启动选项',
      props.name,
    )
    emit('close')
  } catch (e) {
    feedback.error((e as Error).message)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <el-dialog
    :model-value="true"
    append-to-body
    width="min(520px,95vw)"
    :title="'启动选项 · ' + name"
    @close="emit('close')"
  >
    <el-form label-position="top" :disabled="busy" @submit.prevent="apply">
      <el-form-item label="重启策略"
        ><el-select v-model="restart"
          ><el-option
            v-for="v in ['always', 'unless-stopped', 'on-failure', 'no']"
            :key="v"
            :label="v"
            :value="v" /></el-select
      ></el-form-item>
      <el-form-item label="网络模式"
        ><el-select v-model="network" :disabled="!!original.networks"
          ><el-option label="Compose 网络" value="" /><el-option
            label="host"
            value="host" /><el-option label="none" value="none" /></el-select
      ></el-form-item>
      <el-row :gutter="12"
        ><el-col :span="12"
          ><el-form-item label="CPU 核数"
            ><el-input v-model.trim="cpus" placeholder="不限" /></el-form-item></el-col
        ><el-col :span="12"
          ><el-form-item label="内存额度"
            ><el-input v-model.trim="memory" placeholder="不限，例如 512m" /></el-form-item></el-col
      ></el-row>
      <el-form-item label="端口映射 · 每行一组"
        ><el-input
          v-model="ports"
          type="textarea"
          :disabled="complex(original.ports)"
          placeholder="宿主机端口:容器端口"
      /></el-form-item>
      <el-form-item label="卷映射 · 每行一组"
        ><el-input
          v-model="volumes"
          type="textarea"
          :disabled="complex(original.volumes)"
          placeholder="/srv/data:/data:rw"
      /></el-form-item>
      <p class="app-caption">选项写入 Compose 计划，部署后需手动启动。导入的长格式映射保留原值。</p>
    </el-form>
    <template #footer
      ><el-button @click="emit('close')">取消</el-button
      ><el-button type="primary" :loading="busy" @click="apply">保存计划</el-button></template
    >
  </el-dialog>
</template>
