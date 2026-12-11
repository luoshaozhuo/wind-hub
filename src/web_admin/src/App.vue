<script setup lang="ts">
import { Expand, Fold } from '@element-plus/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import OverviewPage from './pages/OverviewPage.vue'
import SystemOverviewPage from './pages/SystemOverviewPage.vue'
import DevicesPage from './pages/DevicesPage.vue'
import DeviceMonitorPage from './pages/DeviceMonitorPage.vue'
import PointsPage from './pages/PointsPage.vue'
import TasksPage from './pages/TasksPage.vue'
import SinksPage from './pages/SinksPage.vue'
import QualityPage from './pages/QualityPage.vue'
import DebugPage from './pages/DebugPage.vue'
import SystemHealthPage from './pages/SystemHealthPage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import ConfigPage from './pages/ConfigPage.vue'
import ProjectConfigurationPage from './pages/ProjectConfigurationPage.vue'
import DataPathConfigurationPage from './pages/DataPathConfigurationPage.vue'
import OperatingBenefitsPage from './pages/OperatingBenefitsPage.vue'
import ConfigurationUpdatePage from './pages/ConfigurationUpdatePage.vue'
import LogsPage from './pages/LogsPage.vue'
import AdminWorkbenchPage from './pages/AdminWorkbenchPage.vue'
import PipelinePage from './pages/PipelinePage.vue'
import StorageWorkbenchPage from './pages/StorageWorkbenchPage.vue'
import EnergyWorkbenchPage from './pages/EnergyWorkbenchPage.vue'
import ExplorationWorkspacePage from './pages/ExplorationWorkspacePage.vue'
import WorkspacePlaceholderPage from './pages/WorkspacePlaceholderPage.vue'
import AssistantPanel from './components/workbench/AssistantPanel.vue'
import WorkspaceAccount from './components/workbench/WorkspaceAccount.vue'
import DataGovernanceAudit from './pages/DataGovernanceAudit.vue'
import { useAuditAttempt } from './composables/useAuditAttempt'
import { useAuditPreview } from './stores/auditPreview'
import AuditDataPage from './pages/AuditDataPage.vue'
import UserManagementPage from './pages/UserManagementPage.vue'
import { useAccountPreview } from './stores/accountPreview'
import WorkspaceDock from './components/workbench/WorkspaceDock.vue'
import WorkspaceMenu from './components/workbench/WorkspaceMenu.vue'
import SiteDiagnosticsPage from './pages/SiteDiagnosticsPage.vue'
import { WORKBENCH_MOCK } from './api/workbench'
import { useConfigStore } from './stores/config'
import { useServerSnapshot } from './composables/useServerSnapshot'
import { useViewport } from './composables/useViewport'
import {
  benefitPages,
  defaultPage,
  resolveLocation,
  taskPages,
  workspaces,
} from './domain/workspaces'
import type { PageId, WorkspaceId } from './domain/workspaces'

const configStore = useConfigStore()
const account = useAccountPreview()
const signedOut = computed(() => WORKBENCH_MOCK && !account.signedIn)
const { isMobile, isDesktop } = useViewport()
const location = ref(resolveLocation(window.location.hash))
const mobileNavOpen = ref(false)
const sidebarVisible = ref(true)
const signInPassword = ref('')
const signInError = ref('')
const signInBusy = ref(false)
const sidebarOpen = computed(() => (isMobile.value ? mobileNavOpen.value : sidebarVisible.value))
function toggleSidebar() {
  if (isMobile.value) mobileNavOpen.value = !mobileNavOpen.value
  else sidebarVisible.value = !sidebarVisible.value
}
async function reenterPreview() {
  if (signInBusy.value) return
  signInBusy.value = true
  signInError.value = ''
  try {
    await account.signIn(signInPassword.value)
    signInPassword.value = ''
  } catch (cause) {
    signInError.value = cause instanceof Error ? cause.message : '无法进入演示。'
  } finally {
    signInBusy.value = false
  }
}
const selectedSite = ref('')
const configurationTab = ref('project')
const dataPathDirty = ref(false)
const dataPathBusy = ref(false)
const lastPage: Partial<Record<WorkspaceId, PageId>> = {}
const workspace = computed(() => location.value.workspace)
const menu = computed(() => location.value.page)
const inTasks = computed(() => taskPages.some(([key]) => key === menu.value))
const audit = useAuditPreview()
const auditAttempt = useAuditAttempt()
const governanceSection = computed(
  () => taskPages.find(([key]) => key === menu.value && key !== 'DataAudit')?.[1],
)
const governanceEdits: string[] = []
if (WORKBENCH_MOCK) {
  watch(
    [governanceSection, signedOut],
    ([section, out]) => {
      if (section && !out) auditAttempt('打开治理视图', section, '访问', '数据治理')('成功')
    },
    { immediate: true },
  )
  configStore.$onAction(({ name, after }) => {
    if (name === 'mutate' && governanceSection.value) {
      const record = auditAttempt('提交配置修改', governanceSection.value, '修改', '数据治理')
      after(() => {
        const id = record('待核对')
        if (id) governanceEdits.push(id)
      })
    }
    if (name === 'save' && configStore.hydrated && !configStore.saving) {
      const ids = governanceEdits.splice(0)
      after((saved) => {
        for (const id of ids) audit.settle(id, saved === true ? '成功' : '待核对')
      })
    }
  })
}
const benefit = computed(() => benefitPages.find(([key]) => key === menu.value))
const hasWorkspaceMenu = computed(() => workspace.value.id !== 'monitoring')
const windFarms = computed(() => {
  const id = configStore.systemInfo.siteId.trim()
  return id ? [{ id, name: configStore.systemInfo.siteName.trim() || id }] : []
})
const activeSite = computed({
  get: () =>
    windFarms.value.find(({ id }) => id === selectedSite.value)?.id ?? windFarms.value[0]?.id ?? '',
  set: (id: string) => {
    if (windFarms.value.some((site) => site.id === id)) selectedSite.value = id
  },
})
const siteScoped = computed(() => menu.value === 'Overview' || menu.value === 'Debug')
const { connecting, apiError, retry, settingsPending } = useServerSnapshot(
  computed(() => !signedOut.value && (!siteScoped.value || Boolean(activeSite.value))),
)
function openSiteConfig() {
  configurationTab.value = 'project'
  navigate('admin', WORKBENCH_MOCK ? 'Config' : 'Settings')
}
function mayLeaveDataPath() {
  if (dataPathBusy.value) return false
  if (!dataPathDirty.value) return true
  if (!window.confirm('数据通路有未 Apply 的更改。离开将丢弃这些更改，继续吗？')) return false
  dataPathDirty.value = false
  return true
}
function beforeConfigurationTab(next: string | number) {
  return next === 'data-path' || configurationTab.value !== 'data-path' || mayLeaveDataPath()
}
function beforeUnload(event: BeforeUnloadEvent) {
  event.preventDefault()
  event.returnValue = ''
}
watch(
  () => dataPathDirty.value || dataPathBusy.value,
  (pending) => {
    if (pending) window.addEventListener('beforeunload', beforeUnload)
    else window.removeEventListener('beforeunload', beforeUnload)
  },
  { flush: 'sync' },
)

let lastHash = window.location.hash
const syncLocation = () => {
  const next = resolveLocation(window.location.hash)
  if (next.page !== menu.value && !mayLeaveDataPath()) {
    window.history.pushState(
      null,
      '',
      lastHash || window.location.pathname + window.location.search,
    )
    return
  }
  lastHash = window.location.hash
  location.value = next
  lastPage[workspace.value.id] = menu.value
  mobileNavOpen.value = false
}
onMounted(() => window.addEventListener('hashchange', syncLocation))
onBeforeUnmount(() => {
  window.removeEventListener('hashchange', syncLocation)
  window.removeEventListener('beforeunload', beforeUnload)
})
watch(isMobile, (value) => {
  if (!value) mobileNavOpen.value = false
})

function logoutPreview() {
  if (!mayLeaveDataPath()) return
  mobileNavOpen.value = false
  configurationTab.value = 'project'
  signInError.value = ''
  signInPassword.value = ''
  account.signOut()
}
function navigate(id: WorkspaceId, page: PageId) {
  if (page !== menu.value && !mayLeaveDataPath()) return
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
  <main v-if="signedOut" class="preview-signed-out">
    <el-card shadow="never">
      <el-empty description="已退出 wind-hub 演示会话">
        <el-form label-position="top" @submit.prevent="reenterPreview" class="preview-signin-form">
          <el-form-item v-if="account.passwordRequired" label="演示登录密码">
            <el-input v-model="signInPassword" type="password" autocomplete="off" maxlength="64" />
          </el-form-item>
          <el-alert
            v-if="signInError"
            type="error"
            :title="signInError"
            :closable="false"
            show-icon
          />
          <el-button type="primary" native-type="submit" :loading="signInBusy"
            >重新进入演示</el-button
          >
        </el-form>
      </el-empty>
    </el-card>
  </main>
  <el-container v-else direction="vertical" class="app-shell">
    <div class="workbench-top">
      <el-header class="app-header workbench-header">
        <div class="header-title">
          <el-button
            :aria-label="sidebarOpen ? '隐藏侧栏' : '显示侧栏'"
            :title="sidebarOpen ? '隐藏侧栏' : '显示侧栏'"
            :aria-expanded="sidebarOpen"
            :icon="sidebarOpen ? Fold : Expand"
            text
            class="sidebar-toggle"
            @click="toggleSidebar"
          />
          <b>wind-hub</b>
          <span v-if="isDesktop">集成化 UI</span>
        </div>
        <WorkspaceDock v-if="!isMobile" :active="workspace.id" @select="selectWorkspace" />
        <div class="workbench-header-status">
          <el-tag v-if="WORKBENCH_MOCK" type="info" effect="plain">MOCK 预览</el-tag>
          <el-tag v-else type="success">{{ configStore.systemInfo.runtimeStatus }}</el-tag>
          <el-tag
            v-if="(!WORKBENCH_MOCK && isDesktop) || apiError || (!isMobile && connecting)"
            :type="apiError ? 'danger' : connecting ? 'warning' : 'success'"
          >
            {{
              apiError
                ? 'API OFFLINE'
                : connecting
                  ? 'CONNECTING'
                  : WORKBENCH_MOCK
                    ? 'PREVIEW'
                    : 'LIVE'
            }}
          </el-tag>
          <AssistantPanel :mobile="isMobile" />
        </div>
      </el-header>

      <div v-if="isMobile" class="workspace-mobile-picker">
        <el-select :model-value="workspace.id" aria-label="工作主题" @change="selectWorkspace">
          <el-option
            v-for="item in workspaces"
            :key="item.id"
            :value="item.id"
            :label="item.label"
          />
        </el-select>
      </div>
    </div>

    <el-container class="app-main-shell">
      <el-aside
        v-show="sidebarVisible"
        v-if="!isMobile"
        width="var(--app-sidebar-width)"
        class="app-sidebar"
      >
        <nav
          v-if="hasWorkspaceMenu"
          class="workspace-nav-scroll"
          :aria-label="`${workspace.label}菜单`"
        >
          <WorkspaceMenu :workspace="workspace" :active="menu" @select="selectMenu" />
        </nav>
        <WorkspaceAccount @logout="logoutPreview" />
      </el-aside>
      <el-main class="app-main" tabindex="0" aria-label="工作区内容">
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
          <el-tabs
            v-if="inTasks"
            :model-value="menu"
            aria-label="数据治理视图"
            @tab-change="selectMenu($event as PageId)"
          >
            <el-tab-pane v-for="[key, label] in taskPages" :key="key" :label="label" :name="key" />
          </el-tabs>
          <template v-if="siteScoped">
            <template v-if="activeSite">
              <SystemOverviewPage v-if="menu === 'Overview' && WORKBENCH_MOCK" :key="activeSite" />
              <SiteDiagnosticsPage
                v-else-if="WORKBENCH_MOCK"
                :key="activeSite"
                :site-id="activeSite"
              />
              <component :is="legacyPage" v-else-if="legacyPage" :key="activeSite" />
            </template>
            <el-skeleton v-else-if="settingsPending" :rows="3" animated />
            <el-card v-else shadow="never">
              <el-empty description="尚未配置风场">
                <el-button type="primary" class="app-primary-action" @click="openSiteConfig"
                  >前往系统配置</el-button
                >
              </el-empty>
            </el-card>
          </template>
          <section v-else-if="menu === 'Config'" class="configuration-workspace">
            <header class="configuration-heading">
              <h1 class="app-section-title">系统配置</h1>
              <p class="app-body">查看风场设备，管理配置库与模块生效版本。</p>
            </header>
            <el-tabs
              v-model="configurationTab"
              :before-leave="beforeConfigurationTab"
              aria-label="配置视图"
            >
              <el-tab-pane label="项目配置" name="project" lazy>
                <ProjectConfigurationPage
                  v-if="WORKBENCH_MOCK"
                  v-model="activeSite"
                  :farms="windFarms"
                />
                <ConfigPage v-else />
              </el-tab-pane>
              <el-tab-pane label="数据通路" name="data-path" lazy>
                <DataPathConfigurationPage
                  v-if="configurationTab === 'data-path'"
                  :key="activeSite"
                  :site-id="activeSite"
                  @dirty="dataPathDirty = $event"
                  @busy="dataPathBusy = $event"
                />
              </el-tab-pane>
              <el-tab-pane v-if="WORKBENCH_MOCK" label="配置更新" name="reload" lazy>
                <ConfigurationUpdatePage
                  v-if="configurationTab === 'reload'"
                  :key="activeSite"
                  :site-id="activeSite"
                  :site-name="windFarms.find((farm) => farm.id === activeSite)?.name ?? activeSite"
                />
              </el-tab-pane>
            </el-tabs>
          </section>
          <SettingsPage
            v-else-if="menu === 'Settings'"
            v-model:wind-farm="activeSite"
            :wind-farms="windFarms"
          />
          <component :is="legacyPage" v-else-if="legacyPage" />
          <UserManagementPage v-else-if="menu === 'Users'" />
          <AuditDataPage v-else-if="menu === 'Audit'" />
          <DataGovernanceAudit v-else-if="menu === 'DataAudit'" />
          <AdminWorkbenchPage v-else-if="adminSection" :section="adminSection" />
          <DeviceMonitorPage
            v-else-if="menu === 'DeviceMonitor'"
            :key="activeSite"
            :site-id="activeSite"
          />
          <PipelinePage v-else-if="menu === 'Pipeline'" @navigate="selectMenu" />
          <StorageWorkbenchPage v-else-if="menu === 'Storage'" />
          <EnergyWorkbenchPage v-else-if="energySection" :section="energySection" />
          <ExplorationWorkspacePage
            v-else-if="workspace.id === 'analysis'"
            :page="menu"
            @navigate="selectMenu"
          />
          <OperatingBenefitsPage
            v-else-if="benefit"
            :title="benefit[1]"
            :description="benefit[2]"
          />
          <WorkspacePlaceholderPage v-else-if="menu === 'Simulation'" kind="simulation" />
        </section>
      </el-main>
    </el-container>
  </el-container>

  <el-drawer
    v-if="!signedOut"
    v-model="mobileNavOpen"
    direction="ltr"
    size="var(--app-mobile-nav-width)"
    :title="workspace.label"
    class="mobile-nav-drawer"
  >
    <div class="workspace-mobile-sidebar">
      <nav
        v-if="hasWorkspaceMenu"
        class="workspace-nav-scroll"
        :aria-label="`${workspace.label}菜单`"
      >
        <WorkspaceMenu :workspace="workspace" :active="menu" @select="selectMenu" />
      </nav>
      <WorkspaceAccount @logout="logoutPreview" />
    </div>
  </el-drawer>
</template>

<style scoped>
.workbench-header .header-title {
  align-items: center;
  flex-direction: row;
  max-width: 100%;
}
.sidebar-toggle {
  flex: none;
  padding-inline: var(--app-space-2);
}
.preview-signin-form {
  display: grid;
  gap: var(--app-space-3);
}
.app-sidebar,
.workspace-mobile-sidebar {
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  overflow: hidden;
  min-height: 0;
}
.workspace-mobile-sidebar {
  height: 100%;
}
.workspace-nav-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}
.preview-signed-out {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: var(--app-space-4);
}

.configuration-workspace {
  min-width: 0;
  --el-color-primary: var(--app-status-info);
}
.configuration-heading {
  display: grid;
  gap: var(--app-space-1);
  margin-bottom: var(--app-space-3);
}
.configuration-heading p {
  margin: 0;
}
</style>
