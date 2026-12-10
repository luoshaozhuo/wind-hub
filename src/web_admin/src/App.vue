<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import OverviewPage from './pages/OverviewPage.vue'
import DevicesPage from './pages/DevicesPage.vue'
import PointsPage from './pages/PointsPage.vue'
import TasksPage from './pages/TasksPage.vue'
import SinksPage from './pages/SinksPage.vue'
import QualityPage from './pages/QualityPage.vue'
import DebugPage from './pages/DebugPage.vue'
import SystemHealthPage from './pages/SystemHealthPage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import ConfigPage from './pages/ConfigPage.vue'
import LogsPage from './pages/LogsPage.vue'
import AdminWorkbenchPage from './pages/AdminWorkbenchPage.vue'
import PipelinePage from './pages/PipelinePage.vue'
import StorageWorkbenchPage from './pages/StorageWorkbenchPage.vue'
import EnergyWorkbenchPage from './pages/EnergyWorkbenchPage.vue'
import DataExplorePage from './pages/DataExplorePage.vue'
import WorkspacePlaceholderPage from './pages/WorkspacePlaceholderPage.vue'
import WorkspaceMenu from './components/workbench/WorkspaceMenu.vue'
import { WORKBENCH_MOCK } from './api/workbench'
import { useConfigStore } from './stores/config'
import { useServerSnapshot } from './composables/useServerSnapshot'
import { useViewport } from './composables/useViewport'
import { defaultPage, resolveLocation, workspaces } from './domain/workspaces'
import type { PageId, WorkspaceId } from './domain/workspaces'

const configStore = useConfigStore()
const { connecting, apiError, retry } = useServerSnapshot()
const { isMobile, isDesktop } = useViewport()
const location = ref(resolveLocation(window.location.hash))
const mobileNavOpen = ref(false)
const lastPage: Partial<Record<WorkspaceId, PageId>> = {}
const workspace = computed(() => location.value.workspace)
const menu = computed(() => location.value.page)
const syncLocation = () => {
  location.value = resolveLocation(window.location.hash)
  lastPage[workspace.value.id] = menu.value
  mobileNavOpen.value = false
}
onMounted(() => window.addEventListener('hashchange', syncLocation))
onBeforeUnmount(() => window.removeEventListener('hashchange', syncLocation))
watch(isMobile, (value) => {
  if (!value) mobileNavOpen.value = false
})

function navigate(id: WorkspaceId, page: PageId) {
  const path = `#/${id}/${page}`
  if (window.location.hash !== path) window.history.pushState(null, '', path)
  syncLocation()
}
function selectWorkspace(value: string | number | boolean) {
  const target = workspaces.find(({ id }) => id === value)
  if (!target || target.id === workspace.value.id) return
  lastPage[workspace.value.id] = menu.value
  navigate(target.id, lastPage[target.id] ?? defaultPage(target))
}
function selectMenu(page: PageId) {
  navigate(workspace.value.id, page)
}

const legacyPages = {
  Overview: OverviewPage,
  Devices: DevicesPage,
  Points: PointsPage,
  Tasks: TasksPage,
  Sinks: SinksPage,
  Quality: QualityPage,
  Debug: DebugPage,
  SystemHealth: SystemHealthPage,
  Settings: SettingsPage,
  Config: ConfigPage,
  Logs: LogsPage,
}
const legacyPage = computed(() =>
  Object.prototype.hasOwnProperty.call(legacyPages, menu.value)
    ? legacyPages[menu.value as keyof typeof legacyPages]
    : undefined,
)
const adminPages = { Modules: 'modules', Deployment: 'deployment', Reload: 'reload' } as const
const adminSection = computed(() =>
  Object.prototype.hasOwnProperty.call(adminPages, menu.value)
    ? adminPages[menu.value as keyof typeof adminPages]
    : undefined,
)
const energyPages = {
  EnergyDebug: 'debug',
  EnergyControl: 'control',
  EnergyResults: 'results',
} as const
const energySection = computed(() =>
  Object.prototype.hasOwnProperty.call(energyPages, menu.value)
    ? energyPages[menu.value as keyof typeof energyPages]
    : undefined,
)
</script>

<template>
  <el-container direction="vertical" class="app-shell">
    <div class="workbench-top">
      <el-header class="app-header">
        <div class="header-title">
          <b>wind-hub · 集成化 UI</b>
          <span v-if="isDesktop">{{ configStore.systemInfo.siteName }}</span>
        </div>
        <div class="header-spacer" />
        <el-tag v-if="WORKBENCH_MOCK" type="warning" effect="plain">MOCK</el-tag>
        <el-tag v-else type="success">{{ configStore.systemInfo.runtimeStatus }}</el-tag>
        <el-tag
          v-if="!isMobile || apiError"
          :type="apiError ? 'danger' : connecting ? 'warning' : 'success'"
          >{{
            apiError
              ? 'API OFFLINE'
              : connecting
                ? 'CONNECTING'
                : WORKBENCH_MOCK
                  ? 'PREVIEW'
                  : 'LIVE'
          }}</el-tag
        >
      </el-header>

      <nav v-if="!isMobile" class="workspace-tabs" aria-label="工作主题">
        <el-tabs :model-value="workspace.id" @tab-change="selectWorkspace">
          <el-tab-pane
            v-for="item in workspaces"
            :key="item.id"
            :name="item.id"
            :label="item.label"
          />
        </el-tabs>
      </nav>
      <div v-else class="workspace-mobile-picker">
        <el-select :model-value="workspace.id" aria-label="工作主题" @change="selectWorkspace">
          <el-option
            v-for="item in workspaces"
            :key="item.id"
            :value="item.id"
            :label="item.label"
          />
        </el-select>
        <el-button aria-label="打开主题菜单" @click="mobileNavOpen = true">菜单</el-button>
      </div>
    </div>

    <el-container class="app-main-shell">
      <el-aside v-if="!isMobile" width="var(--app-sidebar-width)" class="app-sidebar">
        <nav :aria-label="`${workspace.label}菜单`">
          <WorkspaceMenu :workspace="workspace" :active="menu" @select="selectMenu" />
        </nav>
      </el-aside>
      <el-main class="app-main">
        <el-alert
          v-if="apiError"
          :title="apiError"
          type="error"
          show-icon
          :closable="false"
          class="app-api-error"
        >
          <template #default><el-button size="small" @click="retry">Retry</el-button></template>
        </el-alert>
        <section class="content">
          <component :is="legacyPage" v-if="legacyPage" />
          <AdminWorkbenchPage v-else-if="adminSection" :section="adminSection" />
          <PipelinePage v-else-if="menu === 'Pipeline'" @navigate="selectMenu" />
          <StorageWorkbenchPage v-else-if="menu === 'Storage'" />
          <EnergyWorkbenchPage v-else-if="energySection" :section="energySection" />
          <DataExplorePage v-else-if="menu === 'Explore'" />
          <WorkspacePlaceholderPage
            v-else-if="menu === 'AnalysisMethods'"
            kind="analysis"
            @explore="selectMenu('Explore')"
          />
          <WorkspacePlaceholderPage v-else-if="menu === 'Simulation'" kind="simulation" />
        </section>
      </el-main>
    </el-container>
  </el-container>

  <el-drawer
    v-model="mobileNavOpen"
    direction="ltr"
    size="var(--app-mobile-nav-width)"
    :title="workspace.label"
    class="mobile-nav-drawer"
  >
    <WorkspaceMenu :workspace="workspace" :active="menu" @select="selectMenu" />
  </el-drawer>
</template>
