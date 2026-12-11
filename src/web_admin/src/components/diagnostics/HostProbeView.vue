<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { siteDiagnosticsApi } from '../../api/workbench'
import {
  normalizeProbeIp,
  type DiagnosticInstance,
  type HostProbeResult,
  type HostProbeTarget,
  type PortObservation,
} from '../../domain/siteDiagnostics'

const props = defineProps<{
  siteId: string
  instances: DiagnosticInstance[]
  catalogPending: boolean
  catalogError: boolean
}>()
const mode = ref<'instance' | 'ip'>('instance')
const instanceId = ref('')
const address = ref('')
const result = ref<HostProbeResult | null>(null)
const busy = ref(false)
const error = ref('')
let pending: AbortController | null = null

const instance = computed(() => props.instances.find((entry) => entry.id === instanceId.value))
const addressError = computed(() =>
  mode.value === 'ip' && address.value.trim() && !normalizeProbeIp(address.value)
    ? '请输入有效的 IPv4 或 IPv6 地址，不含端口或网段。'
    : '',
)
const target = computed<HostProbeTarget | null>(() => {
  if (mode.value === 'instance')
    return instance.value && normalizeProbeIp(instance.value.address)
      ? { kind: 'instance', instanceId: instance.value.id }
      : null
  const ip = normalizeProbeIp(address.value)
  return ip ? { kind: 'ip', ip } : null
})
const hostStates = {
  responded: ['有响应', 'success'],
  'no-response': ['无响应', 'warning'],
  'not-checked': ['未检测', 'info'],
} as const
const portStates = {
  open: ['开放', 'success'],
  closed: ['关闭', 'info'],
  'not-checked': ['未检测', 'info'],
} as const

function reset() {
  pending?.abort()
  pending = null
  busy.value = false
  error.value = ''
  result.value = null
}
watch([mode, instanceId, address, () => instance.value?.address], reset, { flush: 'sync' })
onBeforeUnmount(reset)

async function probe() {
  if (busy.value || !target.value) return
  reset()
  const request = new AbortController()
  pending = request
  busy.value = true
  try {
    const response = await siteDiagnosticsApi.probeHost(props.siteId, target.value, request.signal)
    if (pending === request) result.value = response
  } catch (cause) {
    if (pending === request) error.value = cause instanceof Error ? cause.message : '探测失败。'
  } finally {
    if (pending === request) {
      pending = null
      busy.value = false
    }
  }
}
</script>

<template>
  <div class="host-probe">
    <el-card shadow="never">
      <template #header><h2 class="app-panel-title">探测目标</h2></template>
      <el-form label-position="top" @submit.prevent="probe">
        <el-form-item label="目标来源">
          <el-radio-group v-model="mode">
            <el-radio-button value="instance">选择设备实例</el-radio-button>
            <el-radio-button value="ip">手动输入 IP</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item
          v-if="mode === 'instance'"
          label="设备实例"
          :error="instance && !target ? '这个实例没有有效的 IP，请检查配置。' : undefined"
        >
          <el-select
            v-model="instanceId"
            filterable
            clearable
            class="app-full-width"
            placeholder="选择当前风场的一台设备"
            :loading="catalogPending"
            no-data-text="当前风场没有配置设备实例"
          >
            <el-option
              v-for="entry in instances"
              :key="entry.id"
              :label="entry.id + ' · ' + entry.address"
              :value="entry.id"
            />
          </el-select>
        </el-form-item>
        <el-alert
          v-if="mode === 'instance' && catalogError"
          type="warning"
          title="无法读取当前风场的实例。可改用手动输入 IP。"
          :closable="false"
        />
        <el-form-item v-if="mode === 'ip'" label="IP 地址" :error="addressError || undefined">
          <el-input v-model="address" placeholder="例如 192.168.10.20" clearable />
        </el-form-item>
        <p class="app-caption">一次检查主机响应及全部预设常用 TCP 端口，无需选择端口类型。</p>
        <div class="probe-actions app-actions">
          <el-button
            type="primary"
            class="app-primary-action"
            native-type="submit"
            :disabled="!target"
            :loading="busy"
            >开始探测</el-button
          >
        </div>
      </el-form>
    </el-card>

    <el-card shadow="never">
      <template #header><h2 class="app-panel-title">探测结果</h2></template>
      <el-alert v-if="error" type="warning" :title="error" :closable="false" />
      <el-skeleton v-else-if="busy" :rows="4" animated />
      <template v-else-if="result">
        <el-descriptions :column="1" border size="small">
          <el-descriptions-item label="IP">{{ result.ip }}</el-descriptions-item>
          <el-descriptions-item label="主机名">{{
            result.hostname || (result.state === 'not-checked' ? '未检测' : '未解析')
          }}</el-descriptions-item>
          <el-descriptions-item v-if="result.instanceId" label="实例">{{
            result.instanceId
          }}</el-descriptions-item>
          <el-descriptions-item label="主机响应">
            <el-tag :type="hostStates[result.state][1]" size="small">{{
              hostStates[result.state][0]
            }}</el-tag>
          </el-descriptions-item>
        </el-descriptions>
        <p class="app-caption" v-if="result.state === 'not-checked'">
          Mock 没有此地址的记录，不能判断是否有响应。
        </p>
        <p class="app-caption">端口说明表示预设用途，不等于确认服务或协议可用。</p>
        <el-table :data="result.ports" row-key="port" size="small">
          <el-table-column label="端口" width="88">
            <template #default="{ row }">{{ row.port }}/TCP</template>
          </el-table-column>
          <el-table-column label="状态" width="82">
            <template #default="{ row }">
              <el-tag :type="portStates[(row as PortObservation).state][1]" size="small">
                {{ portStates[(row as PortObservation).state][0] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="说明" prop="description" min-width="146" />
        </el-table>
      </template>
      <el-empty v-else description="选择一台设备实例，或手动输入 IP" :image-size="60" />
    </el-card>
  </div>
</template>

<style scoped>
.probe-actions {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
@media (max-width: 767px) {
  .probe-actions {
    justify-content: flex-start;
  }
}
</style>
