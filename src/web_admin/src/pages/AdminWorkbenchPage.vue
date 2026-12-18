<script setup lang="ts">
import { computed } from 'vue'
import { confirmAction } from '../composables/useEditGuard'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchStatus from '../components/workbench/WorkbenchStatus.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import { useAdminWorkbench } from '../composables/useWorkbench'
import type { AdminOperation, ModuleSummary } from '../domain/workbench'

const props = defineProps<{ section: 'modules' | 'deployment' | 'reload'; compact?: boolean }>()
const { data, error, loading, operate } = useAdminWorkbench()
const content = computed(
  () =>
    ({
      modules: {
        title: '模块状态与启停',
        description: '查看模块运行与实际生效的配置。Configuration 由独立生命周期管理。',
      },
      deployment: {
        title: '系统部署',
        description: '按计划、预检、应用的顺序评审部署，先核对配置服务和实例冲突。',
      },
      reload: {
        title: '配置更新',
        description: '比较 Configuration 的当前配置与各模块实际生效的 config_hash，按模块重载。',
      },
    })[props.section],
)
const phase = computed(() => data.value?.deployment.phase ?? 'plan')
const phaseIndex = computed(() => ({ plan: 0, validated: 1, applied: 3 })[phase.value])

async function run(operation: AdminOperation, label: string, confirm = false) {
  if (confirm) {
    try {
      await confirmAction(`确认执行「${label}」？此操作只影响当前 Mock。`, '确认操作', {
        type: 'warning',
        confirmButtonText: '确认',
        cancelButtonText: '返回',
      })
    } catch {
      return
    }
  }
  operate(operation)
}

function change(module: ModuleSummary, action: 'start' | 'stop' | 'reload') {
  void run(
    { action, id: module.id },
    `${{ start: '启动', stop: '停止', reload: '重载' }[action]} ${module.hostId ? module.hostId + ' / ' : ''}${module.name}`,
    action !== 'start',
  )
}
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader v-if="!compact" v-bind="content" />
    <p v-else class="app-body config-reload-description">{{ content.description }}</p>
    <WorkbenchConnection :feature="content.title" />
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <template v-if="data">
      <WorkbenchPanel
        v-if="section === 'deployment'"
        title="业务服务部署"
        description="Configuration 独立启动；本流程不启动或停止 Configuration。"
      >
        <div class="workbench-stack" v-loading="loading">
          <el-steps :active="phaseIndex" finish-status="success" simple>
            <el-step title="计划" /><el-step title="预检" /><el-step title="应用" />
          </el-steps>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="部署方式">Compose · 业务单实例</el-descriptions-item>
            <el-descriptions-item label="配置指纹">{{
              data.desiredConfigHash
            }}</el-descriptions-item>
            <el-descriptions-item label="示例目标"
              >Collector、Sink、Storage、EnergyManager</el-descriptions-item
            >
          </el-descriptions>
          <el-table v-if="data.deployment.checks.length" :data="data.deployment.checks">
            <el-table-column prop="label" label="预检项" min-width="135" />
            <el-table-column label="状态" width="92"
              ><template #default="{ row }"><WorkbenchStatus :state="row.status" /></template
            ></el-table-column>
            <el-table-column prop="detail" label="结果" min-width="170" />
          </el-table>
          <div class="workbench-actions">
            <el-button :disabled="loading" @click="run({ action: 'plan' }, '生成计划')"
              >生成计划</el-button
            >
            <el-button :disabled="loading" @click="run({ action: 'validate' }, '运行预检')"
              >运行预检</el-button
            >
            <el-button
              type="primary"
              :disabled="phase !== 'validated' || loading"
              @click="run({ action: 'deploy' }, '应用部署', true)"
              >应用部署</el-button
            >
          </div>
        </div>
      </WorkbenchPanel>
      <WorkbenchPanel
        v-else
        :compact="compact"
        :title="section === 'reload' ? '配置一致性' : '服务列表'"
      >
        <template v-if="section === 'reload'" #actions>
          <el-tag effect="plain" :size="compact ? 'small' : undefined"
            >当前配置 {{ data.desiredConfigHash }}</el-tag
          >
        </template>
        <el-table :data="data.modules" v-loading="loading" row-key="id">
          <el-table-column prop="name" label="模块" min-width="170" />
          <el-table-column v-if="section === 'modules'" prop="role" label="职责" min-width="140" />
          <el-table-column label="状态" min-width="98"
            ><template #default="{ row }"><WorkbenchStatus :state="row.state" /></template
          ></el-table-column>
          <el-table-column label="生效配置" min-width="140">
            <template #default="{ row }">
              <span>{{ row.configHash ?? '未加载' }}</span>
              <el-tag
                v-if="row.configHash && row.configHash !== data.desiredConfigHash"
                type="warning"
                effect="plain"
                >待更新</el-tag
              >
            </template>
          </el-table-column>
          <el-table-column fixed="right" label="操作" min-width="130">
            <template #default="{ row }">
              <span v-if="!row.manageable" class="subtle">独立管理</span>
              <el-button
                v-else-if="section === 'reload'"
                link
                type="primary"
                :disabled="loading || (row.state !== 'running' && row.state !== 'degraded')"
                @click="change(row, 'reload')"
                >重载配置</el-button
              >
              <el-button
                v-else-if="row.state === 'stopped'"
                link
                type="primary"
                :disabled="loading"
                @click="change(row, 'start')"
                >启动</el-button
              >
              <el-button
                v-else
                link
                type="danger"
                :disabled="loading || (row.state !== 'running' && row.state !== 'degraded')"
                @click="change(row, 'stop')"
                >停止</el-button
              >
            </template>
          </el-table-column>
        </el-table>
      </WorkbenchPanel>
      <WorkbenchPanel :compact="compact" title="操作记录">
        <el-empty v-if="!data.history.length" description="暂无操作记录" :image-size="48" />
        <el-timeline v-else class="workbench-timeline">
          <el-timeline-item
            v-for="entry in data.history"
            :key="entry.id"
            :timestamp="new Date(entry.time).toLocaleTimeString()"
            >{{ entry.label }}</el-timeline-item
          >
        </el-timeline>
      </WorkbenchPanel>
    </template>
    <el-skeleton v-else-if="loading" animated />
  </div>
</template>

<style scoped>
.config-reload-description {
  margin: 0;
}
</style>
