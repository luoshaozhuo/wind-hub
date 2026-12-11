<script setup lang="ts">
import { computed } from 'vue'
import OverviewCommunicationTag from './OverviewCommunicationTag.vue'
import OverviewRuntimeTag from './OverviewRuntimeTag.vue'
import { useViewport } from '../../composables/useViewport'
import {
  canOperateUnit,
  displayRuntime,
  formatUnitTelemetry,
  type Reachability,
  endpointCountLabel,
  type Endpoint,
  type Host,
  type Lifecycle,
  type Log,
  type Unit,
} from '../../domain/overview'
const props = defineProps<{
  open: boolean
  host?: Host
  unit?: Unit
  unitHostReachability: Reachability
  endpoint?: Endpoint
  logs?: Log[]
  logPending: boolean
  logError: boolean
  pending: boolean
  operationBlocked?: string
  outsidePlan?: boolean
  hostCheck?: { ping: string; ssh: string; docker: string }
  canRemoveAssignment?: boolean
}>()
const unitHostReachable = computed(() => props.unitHostReachability === 'reachable')
const { isMobile } = useViewport()
const emit = defineEmits<{
  close: []
  operate: [action: Lifecycle]
  editPlan: [unitId: string]
  removeAssignment: []
}>()
const title = computed(() => props.host?.id ?? props.unit?.title ?? props.endpoint?.title)
const actions = [
  {
    label: '安装与启动',
    options: [
      ['install', '安装'],
      ['start', '启动'],
    ] as const,
  },
  {
    label: '停止与删除',
    options: [
      ['stop', '停止'],
      ['delete', '删除'],
    ] as const,
  },
] as const
const available = (action: Lifecycle) =>
  !props.pending &&
  !props.operationBlocked &&
  (!props.outsidePlan || (action !== 'install' && action !== 'start')) &&
  unitHostReachable.value &&
  canOperateUnit(props.unit, action)
</script>

<template>
  <el-drawer
    :model-value="open"
    :title="title"
    direction="rtl"
    append-to-body
    :size="isMobile ? '100%' : 'min(var(--app-drawer-width-sm), 45vw)'"
    :lock-scroll="isMobile"
    class="overview-inspector"
    @update:model-value="
      (value: boolean) => {
        if (!value) emit('close')
      }
    "
  >
    <div class="overview-inspector-context app-actions">
      <span v-if="host" class="app-caption">{{ host.address }}</span>
      <OverviewRuntimeTag v-if="unit" :state="displayRuntime(unit.runtime, unitHostReachability)" />
      <el-tag v-if="host || endpoint || (unit && !unit.manageable)" type="info" effect="plain"
        >只读</el-tag
      >
      <el-tag v-if="outsidePlan" type="warning" effect="plain">未列入部署计划</el-tag>
      <el-button v-if="unit" size="small" :disabled="pending" @click="emit('editPlan', unit.id)"
        >通信规划</el-button
      >
      <el-button
        v-if="unit && canRemoveAssignment"
        size="small"
        :disabled="pending"
        @click="emit('removeAssignment')"
        >移出部署清单</el-button
      >
    </div>
    <div class="overview-inspector-body">
      <template v-if="host">
        <el-descriptions v-if="hostCheck" title="Mock 连通性检查" :column="1" border size="small">
          <el-descriptions-item label="Ping">{{ hostCheck.ping }}</el-descriptions-item>
          <el-descriptions-item label="SSH">{{ hostCheck.ssh }}</el-descriptions-item>
          <el-descriptions-item label="Docker">{{ hostCheck.docker }}</el-descriptions-item>
        </el-descriptions>
        <p v-else-if="host.managementReachability !== 'reachable'" class="app-caption">
          以下为上次成功采样。
        </p>
        <section class="inspection-section">
          <h3 class="app-section-title"><span>01</span> Firewall</h3>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="后端">{{ host.firewall.backend }}</el-descriptions-item>
            <el-descriptions-item label="规则状态">{{ host.firewall.rules }}</el-descriptions-item>
          </el-descriptions>
        </section>
        <section class="inspection-section">
          <h3 class="app-section-title"><span>02</span> Ports</h3>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="主机监听">{{
              host.listening.join('、') || '无'
            }}</el-descriptions-item>
            <el-descriptions-item label="Docker 发布">{{
              host.published.join('、') || '无'
            }}</el-descriptions-item>
          </el-descriptions>
        </section>
        <section class="inspection-section">
          <h3 class="app-section-title"><span>03</span> Docker</h3>
          <p class="app-actions">
            <span class="app-body">Docker 引擎</span
            ><OverviewRuntimeTag
              :state="displayRuntime(host.docker, host.managementReachability)"
            />
          </p>
          <el-table :data="host.networks" size="small">
            <el-table-column prop="name" label="网络" min-width="103" />
            <el-table-column prop="driver" label="驱动" width="77" />
            <el-table-column prop="address" label="子网" min-width="105" />
          </el-table>
        </section>
      </template>
      <template v-else-if="unit">
        <section class="inspection-section">
          <h3 class="app-section-title"><span>01</span> 部署位置与网络</h3>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="所在宿主机">{{ unit.hostId }}</el-descriptions-item>
            <el-descriptions-item v-if="unit.runtime !== 'not-installed'" label="容器 hostname">{{
              unit.hostname
            }}</el-descriptions-item>
            <el-descriptions-item label="Docker 网络">
              <template v-if="unit.runtime === 'not-installed'">未部署</template>
              <div v-else v-for="network in unit.networks" :key="network.name">
                {{ network.name }} · {{ network.driver }}<br />{{ network.address ?? 'IP 未知' }}
              </div>
            </el-descriptions-item>
          </el-descriptions>
        </section>
        <section class="inspection-section">
          <h3 class="app-section-title"><span>02</span> Info</h3>
          <el-descriptions v-if="unit.info.length" :column="1" border size="small">
            <el-descriptions-item v-for="item in unit.info" :key="item.label" :label="item.label">{{
              item.value
            }}</el-descriptions-item>
          </el-descriptions>
          <p class="app-caption" v-else>此模块暂无 Info 接口数据。</p>
        </section>
        <section class="inspection-section">
          <div class="overview-inspector-heading">
            <h3 class="app-section-title"><span>03</span> Health</h3>
          </div>
          <p v-if="unit.telemetry" class="app-body overview-live-metric">
            <span>{{
              unitHostReachable ? unit.telemetry.label : '上次 · ' + unit.telemetry.label
            }}</span>
            <span>{{ formatUnitTelemetry(unit.telemetry) }}</span>
          </p>
          <p v-if="!unitHostReachable" class="app-caption">
            未确认宿主机可达，无法读取模块当前健康状态。
          </p>
          <el-descriptions v-else-if="unit.health" :column="1" border size="small">
            <el-descriptions-item label="服务健康">{{ unit.health.summary }}</el-descriptions-item>
            <el-descriptions-item
              v-for="check in unit.health.checks"
              :key="check.label"
              :label="check.label"
              ><el-tag
                class="app-status-tag"
                :class="'app-state-' + check.tone"
                :type="check.tone"
                effect="plain"
                >{{ check.value }}</el-tag
              ></el-descriptions-item
            >
            <el-descriptions-item label="采样时间">{{
              unit.health.sampledAt
                ? new Date(unit.health.sampledAt).toLocaleTimeString()
                : '待采样'
            }}</el-descriptions-item>
          </el-descriptions>
          <p class="app-caption" v-else>此模块暂无 Health 接口数据。</p>
        </section>
        <section class="overview-logs">
          <h3 class="app-section-title">
            Logs
            <span class="app-caption">{{
              unitHostReachable ? '最近 10 条 · 每秒更新' : '上次可用的日志（最多 10 条）'
            }}</span>
          </h3>
          <el-skeleton v-if="logPending && !logs?.length" :rows="2" animated />
          <template v-else>
            <el-alert
              v-if="logError"
              :title="logs?.length ? '日志更新失败，正在显示上次记录。' : '暂时无法读取日志。'"
              type="warning"
              :closable="false"
            />
            <ol v-if="logs?.length" class="overview-log-list app-mono" aria-label="最近日志">
              <li v-for="row in logs" :key="row.id">
                <time>{{ new Date(row.time).toLocaleTimeString() }}</time> {{ row.level }}
                {{ row.message }}
              </li>
            </ol>
            <p v-else-if="!logError" class="app-caption">暂无日志。</p>
          </template>
        </section>
      </template>
      <section v-else-if="endpoint" class="overview-endpoint">
        <h3 class="app-section-title">
          端点通信状态
          <el-tag
            type="info"
            effect="plain"
            class="app-status-tag app-state-info overview-endpoint-count"
            title="正常数 / 总数"
            :aria-label="'正常数 / 总数：' + endpointCountLabel(endpoint.peers)"
            >{{ endpointCountLabel(endpoint.peers) }}</el-tag
          >
        </h3>
        <el-table :data="endpoint.peers" size="small">
          <el-table-column prop="label" label="端点" />
          <el-table-column label="通信状态">
            <template #default="{ row }"><OverviewCommunicationTag :state="row.state" /></template>
          </el-table-column>
        </el-table>
      </section>
    </div>
    <template v-if="unit?.manageable" #footer>
      <div class="overview-inspector-foot">
        <p class="app-caption overview-operation-hint">
          {{
            operationBlocked ??
            (!unitHostReachable
              ? '未确认宿主机可达，暂不可操作。'
              : !unit.deleteSupported
                ? '当前后端不支持单模块删除。'
                : unit.runtime === 'running'
                  ? '运行中，仅可停止。'
                  : unit.runtime === 'stopped'
                    ? '已停止，可启动或删除 Mock 实例。'
                    : unit.runtime === 'not-installed'
                      ? '未安装，只可安装；安装后可启动。'
                      : '状态未知，暂不可操作。')
          }}
        </p>
        <div class="overview-footer-actions">
          <div
            v-for="group in actions"
            :key="group.label"
            class="app-actions overview-action-group"
            :aria-label="group.label"
            role="group"
          >
            <el-button
              v-for="[id, label] in group.options"
              :key="id"
              :type="
                available(id)
                  ? id === 'stop' || id === 'delete'
                    ? 'danger'
                    : 'primary'
                  : 'default'
              "
              :class="
                available(id)
                  ? id === 'stop' || id === 'delete'
                    ? 'app-danger-outline'
                    : 'app-primary-action'
                  : undefined
              "
              :plain="id === 'stop' || id === 'delete'"
              :disabled="!available(id)"
              @click="emit('operate', id)"
              >{{ label }}</el-button
            >
          </div>
        </div>
      </div>
    </template>
  </el-drawer>
</template>
