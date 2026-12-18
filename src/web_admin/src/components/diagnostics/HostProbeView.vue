<script setup lang="ts">
import TablePager from '../../components/workbench/TablePager.vue'
import { useTableViewport } from '../../composables/useTableViewport'

import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { siteDiagnosticsApi } from '../../api/workbench'
import {
  normalizeProbeIp,
  subnetOf,
  type DiagnosticInstance,
  type HostProbeResult,
  type HostProbeTarget,
  type PortObservation,
  type SubnetProbeResult,
} from '../../domain/siteDiagnostics'

const props = defineProps<{
  kind: 'hosts' | 'ports'
  siteId: string
  instances: DiagnosticInstance[]
  networks: string[]
  catalogPending: boolean
  catalogError: boolean
}>()
const networkInput = ref('')
const targetInput = ref('')
const hostPage = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(hostPage, 20)
const start = computed(() => (hostPage.value - 1) * pageSize.value)
const network = computed(() => subnetOf(networkInput.value)?.network)
const device = computed(() =>
  props.instances.find(({ id }) => 'instance:' + id === targetInput.value),
)
const target = computed<HostProbeTarget | null>(() => {
  if (device.value)
    return normalizeProbeIp(device.value.address)
      ? { kind: 'instance', instanceId: device.value.id }
      : null
  const ip = normalizeProbeIp(targetInput.value)
  return ip ? { kind: 'ip', ip } : null
})
const portStates = {
  open: ['开放', 'success'],
  closed: ['关闭', 'info'],
  'not-checked': ['未检测', 'info'],
} as const
const hostStates = {
  responded: ['有响应', 'success'],
  'no-response': ['无响应', 'warning'],
  'not-checked': ['未检测', 'info'],
} as const

function useProbe<T>() {
  const result = ref<T | null>(null)
  const busy = ref(false)
  const error = ref('')
  let pending: AbortController | null = null

  function reset() {
    pending?.abort()
    pending = null
    busy.value = false
    error.value = ''
    result.value = null
  }
  onBeforeUnmount(reset)

  async function run(job: (signal: AbortSignal) => Promise<T>) {
    if (busy.value) return
    reset()
    const controller = new AbortController()
    pending = controller
    busy.value = true
    try {
      const response = await job(controller.signal)
      if (pending === controller) result.value = response
    } catch (cause) {
      if (pending === controller)
        error.value = cause instanceof Error ? cause.message : '探测失败。'
    } finally {
      if (pending === controller) {
        busy.value = false
        pending = null
      }
    }
  }
  return { result, busy, error, reset, run }
}
const {
  result: hosts,
  busy: discovering,
  error: hostError,
  reset: resetHosts,
  run: runHosts,
} = useProbe<SubnetProbeResult>()
const {
  result: ports,
  busy: probing,
  error: portError,
  reset: resetPorts,
  run: runPorts,
} = useProbe<HostProbeResult>()
watch(
  networkInput,
  () => {
    hostPage.value = 1
    resetHosts()
  },
  { flush: 'sync' },
)
watch([targetInput, () => device.value?.address], resetPorts, { flush: 'sync' })
function discover() {
  const cidr = network.value
  if (cidr) {
    hostPage.value = 1
    void runHosts((signal) => siteDiagnosticsApi.probeNetwork(props.siteId, cidr, signal))
  }
}
function probe() {
  const endpoint = target.value
  if (endpoint)
    void runPorts((signal) => siteDiagnosticsApi.probePorts(props.siteId, endpoint, signal))
}
</script>

<template>
  <div class="network-probes">
    <el-card v-if="kind === 'hosts'" shadow="never">
      <template #header>
        <div class="probe-heading">
          <h2 class="app-panel-title">主机探测</h2>
          <p class="app-caption">按网段列出有响应的主机。</p>
        </div>
      </template>
      <el-form label-position="top" @submit.prevent="discover">
        <el-form-item
          label="IPv4 网段"
          :error="networkInput && !network ? '请输入有效网段，例如 192.168.10.0/24。' : undefined"
        >
          <el-select
            v-model="networkInput"
            placeholder="选择或输入网段，如 192.168.10.0/24"
            filterable
            allow-create
            default-first-option
            clearable
            class="app-full-width"
            :loading="catalogPending"
          >
            <el-option v-for="cidr in networks" :key="cidr" :label="cidr" :value="cidr" />
          </el-select>
        </el-form-item>
        <div class="probe-actions app-actions">
          <span class="app-caption">手输后按 Enter 确认。</span>
          <el-button
            type="primary"
            class="app-primary-action"
            native-type="submit"
            :disabled="!network"
            :loading="discovering"
            >开始主机探测</el-button
          >
        </div>
      </el-form>
      <el-alert
        v-if="hostError"
        class="app-mt-3"
        type="warning"
        :title="hostError"
        :closable="false"
      />
      <el-skeleton v-else-if="discovering" class="app-mt-3" :rows="3" animated />
      <template v-else-if="hosts">
        <p class="app-caption">{{ hosts.network }} · {{ hosts.hosts.length }} 台有响应</p>
        <div ref="tableViewport" class="app-fit-table">
          <el-table
            :height="tableHeight"
            :data="hosts.hosts.slice(start, start + pageSize)"
            row-key="ip"
            size="small"
            :empty-text="
              hosts.hasSamples ? '模拟样本中没有发现有响应的主机' : 'Mock 暂无此网段样本'
            "
          >
            <el-table-column label="IP" prop="ip" min-width="125" />
            <el-table-column label="主机名" min-width="100">
              <template #default="{ row }">{{ row.hostname ?? '未解析' }}</template>
            </el-table-column>
          </el-table>
          <TablePager
            automatic
            v-model:capacity="capacity"
            v-model:current-page="hostPage"
            :page-size="pageSize"
            :total="hosts.hosts.length"
          />
        </div>
      </template>
    </el-card>
    <el-card v-else shadow="never">
      <template #header>
        <div class="probe-heading">
          <h2 class="app-panel-title">端口探测</h2>
          <p class="app-caption">按单台设备或 IP 检查常用及已配置端口，显示每个端口的结果。</p>
        </div>
      </template>
      <el-form label-position="top" @submit.prevent="probe">
        <el-form-item
          label="设备实例或 IP"
          :error="
            targetInput && !target
              ? device
                ? '此实例没有配置有效 IP。'
                : '请输入一个有效的 IPv4 或 IPv6 地址。'
              : undefined
          "
        >
          <el-select
            v-model="targetInput"
            placeholder="选择一台设备或输入 IP"
            filterable
            allow-create
            default-first-option
            clearable
            class="app-full-width"
            :loading="catalogPending"
          >
            <el-option
              v-for="entry in instances"
              :key="entry.id"
              :label="entry.id + ' · ' + entry.address"
              :value="'instance:' + entry.id"
            />
          </el-select>
        </el-form-item>
        <div class="probe-actions app-actions">
          <span class="app-caption">手输后按 Enter 确认。</span>
          <el-button
            type="primary"
            class="app-primary-action"
            native-type="submit"
            :disabled="!target"
            :loading="probing"
            >开始端口探测</el-button
          >
        </div>
      </el-form>
      <el-alert
        v-if="portError"
        class="app-mt-3"
        type="warning"
        :title="portError"
        :closable="false"
      />
      <el-skeleton v-else-if="probing" class="app-mt-3" :rows="3" animated />
      <template v-else-if="ports">
        <div class="probe-summary app-actions">
          <span class="app-panel-title">{{ ports.ip }}</span>
          <span v-if="ports.hostname || ports.instanceId" class="app-caption">{{
            ports.hostname ?? ports.instanceId
          }}</span>
          <el-tag :type="hostStates[ports.state][1]" size="small">{{
            hostStates[ports.state][0]
          }}</el-tag>
        </div>
        <p v-if="ports.state === 'not-checked'" class="app-caption">
          Mock 暂无该 IP 的探测样本，不判断端口状态。
        </p>
        <p v-else-if="ports.state === 'no-response'" class="app-caption">
          未收到主机响应，端口状态未检测。
        </p>
        <p class="app-caption">
          共 {{ ports.ports.length }} 个端口 ·
          {{ ports.ports.filter((port) => port.state === 'open').length }}
          个开放。说明是端口用途，不等于确认服务可用。
        </p>
        <el-table :data="ports.ports" row-key="port" size="small" empty-text="没有可显示的端口结果">
          <el-table-column label="端口" width="100">
            <template #default="{ row }">{{ row.port }}/TCP</template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <el-tag :type="portStates[(row as PortObservation).state][1]" size="small">{{
                portStates[(row as PortObservation).state][0]
              }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="说明" prop="description" min-width="130" />
        </el-table>
      </template>
    </el-card>
    <el-alert
      v-if="catalogError"
      class="probe-catalog-error"
      type="warning"
      title="暂时无法读取当前风场的可选网段和实例，仍可手动输入。"
      :closable="false"
    />
  </div>
</template>

<style scoped>
.network-probes {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
  gap: var(--app-card-gap);
}
.network-probes > * {
  min-width: 0;
}
.probe-heading {
  display: grid;
  gap: var(--app-space-1);
}
.probe-heading p {
  margin: 0;
}
.probe-actions {
  justify-content: space-between;
  flex-wrap: wrap;
}
.probe-summary {
  flex-wrap: wrap;
  margin-top: var(--app-space-4);
}
.probe-catalog-error {
  grid-column: 1/-1;
}
</style>
