<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessageBox } from 'element-plus'
import { resource } from '../../api/resource'
import { feedback } from '../../composables/feedback'

type Task = {
  settings: { role: string; enabled: boolean; store: boolean; keep_days: number }
  fields: string[]
  status_json: string[]
  points: string[]
  devices: string[]
  schema_id: number
  config_id: string
}
type Catalog = { revision: string; tasks: Task[] }
type Row = {
  record_id: string
  start_time: number
  finish_time: number
  schema_id: number
  config_id: string
  devices: string[]
  values: Record<string, unknown>
}
type Result = { written: string; discarded: string; items: Row[] }
const props = defineProps<{ farm: string }>()
const names: Record<string, string> = {
  'energy-manager': '能量管理',
  commander: '指令下发',
  'data-generator': '数据生成',
  'energy-evaluator': '能量评估',
  sink: '数据转发',
  'web-server': '管理操作',
}
function parseStatus(s: string) {
  return JSON.parse(s) as {
    instance: string
    stale: boolean
    counts: Record<string, number>
    last_error: string
  }
}
const visible = ref(false)
const catalog = ref<Catalog>()
const selected = ref('energy-manager')
const current = computed(() => catalog.value?.tasks.find((t) => t.settings.role === selected.value))
const busy = ref(false)
const result = ref<Result>()
const end = ref(new Date())
const seconds = ref(60)
const rid = ref('')
const days = ref(1095)
watch(current, (t) => {
  days.value = t?.settings.keep_days ?? 1095
})
let generation = 0
watch(
  () => props.farm,
  () => {
    visible.value = false
    catalog.value = undefined
    result.value = undefined
    generation++
    busy.value = false
  },
)
watch(selected, () => {
  result.value = undefined
  rid.value = ''
})
async function request(mode: 'load' | 'query' | 'enabled' | 'store' | 'keep_days') {
  if (busy.value) return
  const id = ++generation
  busy.value = true
  const farm = props.farm
  const task = current.value?.settings
  try {
    if (mode === 'load') {
      const data = await resource<Catalog>(`run-records/tasks?farm_id=${encodeURIComponent(farm)}`)
      if (id === generation) {
        catalog.value = data
        visible.value = true
      }
    } else if (mode === 'query') {
      result.value = undefined
      const to = end.value.getTime() * 1000
      const q = new URLSearchParams({
        farm_id: farm,
        role: selected.value,
        from_us: String(to - seconds.value * 1000000),
        to_us: String(to),
        record_id: rid.value.trim() || '0',
        limit: '50',
      })
      const data = await resource<Result>(`run-records?${q}`)
      if (id === generation) result.value = data
    } else if (task) {
      const label = mode === 'store' ? '落库' : '记录采集'
      const action = task[mode] ? '关闭' : '开启'
      const warning = mode === 'store' && task.store ? '关闭后继续消费并丢弃新记录。' : ''
      if (
        !(await ElMessageBox.confirm(
          `${mode === 'keep_days' ? '确认将保留期设为 ' + days.value + ' 天？缩短后旧记录可能被清除。' : warning + '确认' + action + names[task.role] + '的' + label + '？'}`,
          '修改运行记录任务',
          { type: 'warning' },
        ).then(
          () => true,
          () => false,
        )) ||
        id !== generation
      )
        return
      const data = await resource<Catalog>('run-records/tasks', {
        farm_id: farm,
        role: task.role,
        expected_revision: catalog.value?.revision,
        enabled: task.enabled,
        store: task.store,
        keep_days: task.keep_days,
        [mode]: mode === 'keep_days' ? days.value : !task[mode],
      })
      if (id === generation) {
        catalog.value = data
        feedback.success('任务配置已发布，等待服务读取。')
      }
    }
  } catch (e) {
    if (id === generation) feedback.error(e instanceof Error ? e.message : '运行记录请求失败')
  } finally {
    if (id === generation) busy.value = false
  }
}
function download() {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(result.value?.items, null, 2)], { type: 'application/json' }),
  )
  link.download = selected.value + '-records.json'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
</script>
<template>
  <el-button :loading="busy && !visible" @click="request('load')">运行记录</el-button>
  <el-drawer
    v-model="visible"
    title="运行记录"
    size="min(850px, 96vw)"
    append-to-body
    destroy-on-close
  >
    <div class="records">
      <el-space wrap>
        <el-select v-model="selected" :disabled="busy" aria-label="模块" style="width: 150px"
          ><el-option
            v-for="task in catalog?.tasks"
            :key="task.settings.role"
            :value="task.settings.role"
            :label="names[task.settings.role]"
        /></el-select>
        <el-button :disabled="busy" @click="request('load')">刷新配置</el-button>
      </el-space>
      <template v-if="current">
        <span v-if="!current.status_json.length">暂无生产者状态</span>
        <div v-for="s in current.status_json.map(parseStatus)" :key="s.instance">
          {{ s.instance }} · {{ s.stale ? '状态已过期' : '在线' }} · 采集
          {{ s.counts.accepted ?? 0 }} · 已确认 {{ s.counts.confirmed ?? 0 }} · 积压
          {{ s.counts.backlog }} · 淘汰 {{ s.counts.overflow ?? 0 }} · 过期
          {{ s.counts.expired ?? 0 }} · 重试 {{ s.counts.retry ?? 0 }} · 最近异常
          {{ s.last_error || '无' }}
        </div>
        <el-space wrap>
          <el-switch
            :model-value="current.settings.enabled"
            :disabled="busy"
            active-text="记录采集"
            @change="request('enabled')"
          />
          <el-switch
            :model-value="current.settings.store"
            :disabled="busy"
            active-text="落库"
            @change="request('store')"
          />
          <el-input-number
            v-model="days"
            :min="1"
            :max="36500"
            :precision="0"
            aria-label="保留天数"
          /><el-button
            :disabled="busy || !days || days === current.settings.keep_days"
            @click="request('keep_days')"
            >保存保留天数</el-button
          >
        </el-space>
        <details>
          <summary>字段与设备顺序</summary>
          <p>测点 {{ current.points.join('、') }}</p>
          <p>布局 {{ current.schema_id }} · 配置 {{ current.config_id }}</p>
          <p>{{ current.fields.join(' · ') }}</p>
          <p>{{ current.devices.join('、') }}</p>
        </details>
      </template>
      <el-space wrap
        ><el-date-picker v-model="end" type="datetime" :clearable="false" aria-label="截止时间" />
        <el-select v-model="seconds" style="width: 120px" aria-label="时长"
          ><el-option v-for="n in [10, 60, 600, 3600]" :key="n" :value="n" :label="n + ' 秒'"
        /></el-select>
        <el-input v-model="rid" style="width: 190px" placeholder="记录 ID（可选）" clearable />
        <el-button type="primary" :loading="busy" @click="request('query')">查询</el-button>
        <el-button :disabled="!result?.items.length" @click="download"
          >导出本页</el-button
        ></el-space
      >
      <template v-if="result">
        <span
          >Storage 本次运行写入 {{ result.written }} 条，丢弃 {{ result.discarded }} 条。最多显示 50
          条。</span
        >
        <el-table :data="result.items" empty-text="所选时段无记录"
          ><el-table-column type="expand"
            ><template #default="{ row }">
              <pre>{{ JSON.stringify(row, null, 2) }}</pre>
            </template></el-table-column
          >
          <el-table-column prop="record_id" label="记录 ID" min-width="180" />
          <el-table-column prop="start_time" label="开始时间（微秒）" min-width="170" />
          <el-table-column prop="schema_id" label="布局" min-width="120" />
        </el-table>
      </template>
    </div>
  </el-drawer>
</template>
<style scoped>
.records {
  display: flex;
  flex-direction: column;
  gap: 16px;
  overflow-wrap: anywhere;
}
pre {
  white-space: pre-wrap;
  max-height: 320px;
  overflow: auto;
}
</style>
