<script setup lang="ts">
import ConfigurationHint from '../components/workbench/ConfigurationHint.vue'
import { computed, ref, watch } from 'vue'
import { tracePoint, type LineageData } from '../domain/dataLineage'
import { pointsOfTable } from '../domain/points'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ siteId: string }>()
const {
  data: config,
  error,
  isLoading,
  refetch,
} = useQuery({
  queryKey: ['lineage', props.siteId],
  enabled: !!props.siteId,
  queryFn: ({ signal }) =>
    resource<LineageData>(
      'governance/lineage?farm=' + encodeURIComponent(props.siteId),
      undefined,
      signal,
    ),
  retry: false,
  gcTime: 0,
})
const devices = computed(() => config.value?.devices ?? [])
const deviceId = ref('')
const pointId = ref('')
const device = computed(() => devices.value.find((row) => row.device_id === deviceId.value))
const model = computed(() =>
  config.value?.deviceModels.find((row) => row.id === device.value?.model),
)
const points = computed(() =>
  model.value && config.value ? pointsOfTable(config.value, model.value.point_table) : [],
)

watch(
  [devices, () => props.siteId],
  () => {
    if (!devices.value.some(({ device_id }) => device_id === deviceId.value))
      deviceId.value = devices.value[0]?.device_id ?? ''
  },
  { immediate: true },
)
watch(
  [points, deviceId],
  ([values], old) => {
    if (old?.[1] !== deviceId.value || !values.some(({ point_id }) => point_id === pointId.value))
      pointId.value = values[0]?.point_id ?? ''
  },
  { immediate: true },
)

const trace = computed(() => {
  if (!device.value || !pointId.value) return
  return config.value && tracePoint(config.value, device.value, pointId.value)
})
const links = computed(() => config.value?.links ?? [])
const originLabel = { inherited: '继承', local: '本表定义', override: '本表覆盖' }
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchPanel
      compact
      title="测点血缘"
      description="按设备和测点查看来源、处理步骤与分发目标。仅显示已应用的配置。"
    >
      <div v-if="devices.length" class="lineage-filters">
        <div class="lineage-field">
          <span class="app-caption">设备</span>
          <el-select v-model="deviceId" aria-label="设备" filterable placeholder="请选择设备">
            <el-option
              v-for="row in devices"
              :key="row.device_id"
              :value="row.device_id"
              :label="row.device_id"
            />
          </el-select>
        </div>
        <div class="lineage-field">
          <span class="app-caption">测点</span>
          <el-select
            v-model="pointId"
            aria-label="测点"
            filterable
            :disabled="!points.length"
            placeholder="请选择测点"
          >
            <el-option
              v-for="point in points"
              :key="point.point_id"
              :value="point.point_id"
              :label="
                point.point_id === point.variable_name
                  ? point.point_id
                  : point.point_id + ' · ' + point.variable_name
              "
            />
          </el-select>
        </div>
        <el-tag type="info" effect="plain">配置路径 · 未核验交付</el-tag>
      </div>

      <el-skeleton v-if="isLoading" animated />
      <el-result v-else-if="error" icon="error" :title="error.message"
        ><template #extra><el-button @click="refetch()">重试</el-button></template></el-result
      >
      <ConfigurationHint
        v-else-if="!trace"
        :message="
          devices.length
            ? '当前设备没有可追溯的测点，请核对点表成员。'
            : '当前没有可追溯的设备，请核对设备实例及型号。'
        "
        :to="devices.length ? 'points' : 'devices'"
      />
      <template v-else>
        <ol class="lineage-stages">
          <li>
            <h3 class="app-panel-title">01 数据来源</h3>
            <dl class="lineage-values">
              <dt>设备</dt>
              <dd>
                {{ deviceId }}<span v-if="device?.host"> · {{ device.host }}</span>
              </dd>
              <dt>型号</dt>
              <dd>{{ trace.model.model || trace.model.id }}</dd>
              <dt>协议</dt>
              <dd>{{ trace.model.protocol.toUpperCase() }}</dd>
              <dt>点表</dt>
              <dd>{{ trace.table.id }} · {{ originLabel[trace.origin] }}</dd>
              <dt>原始测点</dt>
              <dd>{{ trace.point.point_id }}</dd>
              <dt>协议地址</dt>
              <dd>{{ trace.route }}</dd>
            </dl>
          </li>
          <li>
            <h3 class="app-panel-title">02 协议解码</h3>
            <dl class="lineage-values">
              <dt>处理规则</dt>
              <dd>按 {{ trace.model.protocol.toUpperCase() }} 地址定义读取，并按配置类型解码</dd>
              <dt>数据类型</dt>
              <dd>{{ trace.point.data_type }}</dd>
            </dl>
          </li>
          <li>
            <h3 class="app-panel-title">03 业务转换</h3>
            <dl class="lineage-values">
              <dt>算法</dt>
              <dd>{{ trace.method.name }}</dd>
              <dt>规则</dt>
              <dd>{{ trace.method.description }}</dd>
              <dt>业务点</dt>
              <dd>{{ trace.point.variable_name || '未配置' }}</dd>
              <dt>单位</dt>
              <dd>{{ trace.unit || '未配置' }}</dd>
              <dt>其他处理</dt>
              <dd>未核验</dd>
            </dl>
          </li>
          <li>
            <h3 class="app-panel-title">04 采集与分发</h3>
            <dl class="lineage-values">
              <dt>所属测点组</dt>
              <dd>{{ trace.point.point_groups.join('、') || '未分组' }}</dd>
              <dt>匹配任务</dt>
              <dd>{{ trace.tasks.length ? trace.tasks.length + ' 项' : '未匹配' }}</dd>
              <dt>运行证据</dt>
              <dd>未核验，配置不代表实际数据已送达</dd>
            </dl>
          </li>
        </ol>
        <el-table :data="trace.tasks" size="small" empty-text="没有匹配此设备及测点组的采集任务">
          <el-table-column label="采集任务" prop="id" min-width="155" />
          <el-table-column label="测点组" prop="group" min-width="90" />
          <el-table-column label="周期" min-width="80">
            <template #default="{ row }">{{
              row.interval == null ? '未配置' : row.interval + ' s'
            }}</template>
          </el-table-column>
          <el-table-column label="配置状态" prop="status" min-width="110" />
          <el-table-column label="分发目标" min-width="205">
            <template #default="{ row }">
              {{
                row.destinations
                  .map((target: { id: string; type: string; status: string }) =>
                    [target.id, target.type.toUpperCase(), target.status]
                      .filter(Boolean)
                      .join(' · '),
                  )
                  .join('；') || '未配置分发'
              }}
            </template>
          </el-table-column>
        </el-table>
      </template>
    </WorkbenchPanel>

    <WorkbenchPanel
      compact
      title="服务级数据链路"
      description="这里只显示部署中配置的服务角色关系，不代表所选测点走过每条链路。控制流和配置依赖不计入。"
    >
      <el-table :data="links" size="small" empty-text="当前风场暂无已配置的数据链路">
        <el-table-column label="上游" prop="from" min-width="125" />
        <el-table-column label="下游" prop="to" min-width="125" />
        <el-table-column label="关系" prop="relation" min-width="150" />
      </el-table>
    </WorkbenchPanel>
  </div>
</template>

<style scoped>
.lineage-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--app-space-3);
  margin-block-end: var(--app-space-3);
}
.lineage-field {
  display: grid;
  gap: var(--app-space-1);
  flex: 0 1 var(--app-field-width-lg);
  min-width: 0;
}
.lineage-stages {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
  gap: var(--app-space-3);
  margin: 0 0 var(--app-space-3);
  padding: 0;
  list-style: none;
}
.lineage-stages li {
  padding: var(--app-space-3);
  border: var(--app-line-thin) var(--el-border-color-lighter);
  border-radius: var(--el-border-radius-base);
  background: var(--el-fill-color-extra-light);
}
.lineage-values {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: var(--app-space-1) var(--app-space-2);
  margin-block: var(--app-space-2) 0;
  font-size: var(--app-font-label);
}
.lineage-values dt {
  color: var(--el-text-color-secondary);
}
.lineage-values dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
