<script setup lang="ts">
import { computed } from 'vue'
import { Close } from '@element-plus/icons-vue'
import {
  lifecycleByState,
  reachCount,
  reachLabel,
  runtimeLabel,
  type Endpoint,
  type Host,
  type Lifecycle,
  type Log,
  type Unit,
} from '../../domain/overview'
const props = defineProps<{
  host?: Host
  unit?: Unit
  endpoint?: Endpoint
  logs?: Log[]
  logPending: boolean
  logError: boolean
  pending: boolean
}>()
const emit = defineEmits<{ close: []; operate: [action: Lifecycle] }>()
const title = computed(() => props.host?.id ?? props.unit?.title ?? props.endpoint?.title)
const verbs = [
  ['install', '部署'],
  ['start', '启动'],
  ['stop', '停止'],
] as const
const permitted = computed(() =>
  props.unit?.manageable ? lifecycleByState[props.unit.runtime] : null,
)
</script>

<template>
  <aside class="overview-inspector" :aria-label="`${title}详情`">
    <header class="overview-inspector-head">
      <h2>{{ title }}</h2>
      <el-button text :icon="Close" circle aria-label="关闭详情" @click="emit('close')" />
      <span v-if="host" class="overview-secondary">{{ host.role }} · {{ host.address }}</span>
      <el-tag v-if="unit" :type="unit.runtime === 'running' ? 'success' : 'info'" effect="light">{{
        runtimeLabel[unit.runtime]
      }}</el-tag>
      <el-tag v-if="host || endpoint || (unit && !unit.manageable)" type="info" effect="plain"
        >只读</el-tag
      >
    </header>
    <div class="overview-inspector-body">
      <template v-if="host">
        <section class="inspection-section">
          <h3><span>01</span> Firewall</h3>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="后端">{{ host.firewall.backend }}</el-descriptions-item>
            <el-descriptions-item label="规则状态">{{ host.firewall.rules }}</el-descriptions-item>
          </el-descriptions>
        </section>
        <section class="inspection-section">
          <h3><span>02</span> Ports</h3>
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
          <h3><span>03</span> Docker</h3>
          <p class="overview-unit-note">
            <i :class="`state-${host.docker}`" />引擎{{ runtimeLabel[host.docker] }}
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
          <h3><span>01</span> 部署位置与网络</h3>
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
          <h3><span>02</span> Info</h3>
          <el-descriptions v-if="unit.info.length" :column="1" border size="small">
            <el-descriptions-item v-for="item in unit.info" :key="item.label" :label="item.label">{{
              item.value
            }}</el-descriptions-item>
          </el-descriptions>
          <p class="overview-secondary" v-else>此模块暂无 Info 接口数据。</p>
        </section>
        <section class="inspection-section">
          <h3><span>03</span> Health</h3>
          <el-descriptions v-if="unit.health" :column="1" border size="small">
            <el-descriptions-item label="服务健康">{{ unit.health.summary }}</el-descriptions-item>
            <el-descriptions-item
              v-for="check in unit.health.checks"
              :key="check.label"
              :label="check.label"
              ><el-tag :type="check.tone" effect="plain">{{
                check.value
              }}</el-tag></el-descriptions-item
            >
            <el-descriptions-item label="采样时间">{{
              new Date(unit.health.sampledAt).toLocaleTimeString()
            }}</el-descriptions-item>
          </el-descriptions>
          <p class="overview-secondary" v-else>此模块暂无 Health 接口数据。</p>
        </section>
        <section class="overview-logs">
          <h3>Logs <span class="overview-secondary">最近 10 条</span></h3>
          <el-skeleton v-if="logPending" :rows="2" animated />
          <el-alert
            v-else-if="logError"
            title="日志加载失败，关闭后重新打开可重试。"
            type="error"
            :closable="false"
          />
          <p v-else-if="!logs?.length" class="overview-secondary">暂无日志。</p>
          <ol v-else class="overview-log-list" aria-label="最近日志">
            <li v-for="(row, i) in logs" :key="i">
              <time>{{ new Date(row.time).toLocaleTimeString() }}</time> {{ row.level }}
              {{ row.message }}
            </li>
          </ol>
        </section>
      </template>
      <section v-else-if="endpoint" class="overview-endpoint">
        <h3>
          端点可达性
          <el-tag effect="plain"
            >{{ reachCount(endpoint.peers) }}/{{ endpoint.peers.length }} 可达</el-tag
          >
        </h3>
        <el-table :data="endpoint.peers" size="small">
          <el-table-column prop="label" label="端点" />
          <el-table-column label="状态">
            <template #default="{ row }"
              ><span class="overview-unit-note"
                ><i :class="`state-${row.state}`" />{{
                  reachLabel[row.state as keyof typeof reachLabel]
                }}</span
              ></template
            >
          </el-table-column>
        </el-table>
      </section>
    </div>
    <footer v-if="unit?.manageable" class="overview-inspector-foot">
      <div>
        <el-button
          v-for="[id, label] in verbs"
          :key="id"
          :type="id === 'stop' ? 'danger' : 'primary'"
          plain
          :disabled="pending || permitted !== id"
          @click="emit('operate', id)"
          >{{ label }}</el-button
        >
        <el-button disabled>删除</el-button>
      </div>
      <span class="overview-secondary">当前后端不支持单模块删除。</span>
    </footer>
  </aside>
</template>
