<script setup lang="ts">
import { Expand, Fold } from '@element-plus/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import OverviewPage from './pages/OverviewPage.vue'
import NativeConfigTable from './native-config/NativeConfigTable.vue'
import { dictionaries, points as nativePoints, taskTable } from './native-config/catalog'
import {
  initializeNative,
  nativeDraft,
  nativeFarm,
  nativeMode,
  nativeReady,
  selectNativeFarm,
} from './native-config/store'
import SystemOverviewPage from './pages/SystemOverviewPage.vue'
import DevicesPage from './pages/DevicesPage.vue'
import DeviceMonitorPage from './pages/DeviceMonitorPage.vue'
import DeviceOverviewPage from './pages/DeviceOverviewPage.vue'
import PointsPage from './pages/PointsPage.vue'
import TasksPage from './pages/TasksPage.vue'
import SinksPage from './pages/SinksPage.vue'
import QualityPage from './pages/QualityPage.vue'
import DebugPage from './pages/DebugPage.vue'
import SystemHealthPage from './pages/SystemHealthPage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import ConfigPage from './pages/ConfigPage.vue'
import OperatingBenefitsPage from './pages/OperatingBenefitsPage.vue'
import DataLineagePreview from './pages/DataLineagePreview.vue'
import NativeTaskPreview from './components/workbench/NativeTaskPreview.vue'
import ConfigDraftEditor from './components/workbench/ConfigDraftEditor.vue'
import WorkbenchHeader from './components/workbench/WorkbenchHeader.vue'
import ProjectSettingsPage from './pages/ProjectSettingsPage.vue'
import LogsPage from './pages/LogsPage.vue'
import AdminWorkbenchPage from './pages/AdminWorkbenchPage.vue'
import PipelinePage from './pages/PipelinePage.vue'
import StorageWorkbenchPage from './pages/StorageWorkbenchPage.vue'
import EnergyParametersPage from './pages/EnergyParametersPage.vue'
import EnergyWorkbenchPage from './pages/EnergyWorkbenchPage.vue'
import DataExplorePage from './pages/DataExplorePage.vue'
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
import { openDatabase } from './mocks/configDraft'
import { previewFarms, selectedPreviewFarm, selectPreviewFarm } from './mocks/farmCatalog'
import { WORKBENCH_MOCK } from './api/workbench'
import { useConfigStore } from './stores/config'
import { useServerSnapshot } from './composables/useServerSnapshot'
import { useViewport } from './composables/useViewport'
import {
  benefitPages,
  defaultPage,
  governancePages,
  previewPageAvailable,
  previewRoute,
  resolveAdminPreviewLocation,
  resolveLocation,
  taskConfigTabs,
  taskPages,
  workspacePreview,
  workspaces,
} from './domain/workspaces'
import type { PageId, TaskConfigTab, WorkspaceId } from './domain/workspaces'

const configStore = useConfigStore()
if (WORKBENCH_MOCK) void initializeNative()
const nativeActive = computed(() => WORKBENCH_MOCK && nativeMode.value && !!nativeDraft.value)
const account = useAccountPreview()
const signedOut = computed(() => WORKBENCH_MOCK && !account.signedIn)
const { isMobile, isDesktop } = useViewport()
const readLocation = (): ReturnType<typeof resolveAdminPreviewLocation> =>
  WORKBENCH_MOCK
    ? resolveAdminPreviewLocation(window.location.hash)
    : resolveLocation(window.location.hash)
const location = ref(readLocation())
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
const configurationTab = ref(location.value.configurationTab ?? 'project')
const taskTab = computed(() => location.value.taskTab ?? 'collect')
const lastPage: Partial<Record<WorkspaceId, PageId>> = {}
const workspace = computed(() => location.value.workspace)
const menu = computed(() => location.value.page)
const governanceTabs = WORKBENCH_MOCK ? governancePages : taskPages
const inTasks = computed(() => governanceTabs.some(([key]) => key === menu.value))
const audit = useAuditPreview()
const auditAttempt = useAuditAttempt()
const governanceSection = computed(() => {
  if (WORKBENCH_MOCK && menu.value === 'Config') {
    if (configurationTab.value === 'device-types') return '设备类型'
    if (configurationTab.value === 'points') return '测点配置'
  }
  if (WORKBENCH_MOCK && menu.value === 'TaskConfig')
    return taskConfigTabs.find(([key]) => key === taskTab.value)?.[1]
  return governanceTabs.find(([key]) => key === menu.value && key !== 'DataAudit')?.[1]
})
const governanceEdits: string[] = []
if (WORKBENCH_MOCK) {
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
const workspacePageTitle = computed(
  () =>
    workspace.value.sections
      .flatMap((section) => [...section.pages] as [PageId, string][])
      .find(([id]) => id === menu.value)?.[1] ?? '分析工具',
)
const preview = computed(() => workspacePreview(menu.value))
const windFarms = computed(() => {
  if (nativeActive.value) return nativeDraft.value?.farms ?? []
  const id = configStore.systemInfo.siteId.trim()
  const base = id ? { id, name: configStore.systemInfo.siteName.trim() || id } : null
  const known = previewFarms(base)
  const opened = WORKBENCH_MOCK ? openDatabase() : undefined
  if (opened)
    return (opened.farms ?? []).map((farm) =>
      farm.name === farm.id ? (known.find((item) => item.id === farm.id) ?? farm) : farm,
    )
  return WORKBENCH_MOCK ? [] : base ? [base] : []
})
const activeSite = computed({
  get: () => {
    if (nativeActive.value) return nativeFarm.value
    const selected = WORKBENCH_MOCK ? selectedPreviewFarm() : selectedSite.value
    return windFarms.value.find(({ id }) => id === selected)?.id ?? windFarms.value[0]?.id ?? ''
  },
  set: (id: string) => {
    if (id && !windFarms.value.some((site) => site.id === id)) return
    if (nativeActive.value) {
      selectNativeFarm(id)
      return
    }
    if (WORKBENCH_MOCK) selectPreviewFarm(id)
    else selectedSite.value = id
  },
})
const farmLocked = computed(() => WORKBENCH_MOCK && !activeSite.value)
const waitingForFarm = computed(() => WORKBENCH_MOCK && !nativeReady.value)
const siteScoped = computed(() => menu.value === 'Debug')
// These views currently have only a seeded dataset. Do not show it for another wind farm.
const seededSiteView = computed(
  () =>
    (['benefits', 'energy', 'analysis'].includes(workspace.value.id) && !preview.value) ||
    (inTasks.value &&
      !['Pipeline', 'Points', 'DataLineage', 'DataAudit', 'Storage'].includes(menu.value)) ||
    menu.value === 'Reload',
)
const { connecting, apiError, retry, settingsPending } = useServerSnapshot(
  computed(() => !signedOut.value && (!siteScoped.value || Boolean(activeSite.value))),
)
function openSiteConfig() {
  configurationTab.value = 'project'
  navigate('admin', WORKBENCH_MOCK ? 'Config' : 'Settings')
}
const syncLocation = () => {
  const guarded =
    WORKBENCH_MOCK && nativeReady.value
      ? previewRoute(window.location.hash, !farmLocked.value)
      : undefined
  const next = guarded?.target ?? readLocation()
  if (guarded?.redirect) window.history.replaceState(null, '', '#/admin/Config')
  if (farmLocked.value) configurationTab.value = 'project'
  else if (next.configurationTab) configurationTab.value = next.configurationTab
  location.value = next
  lastPage[workspace.value.id] = menu.value
  mobileNavOpen.value = false
}
onMounted(() => window.addEventListener('hashchange', syncLocation))
watch(
  [waitingForFarm, farmLocked],
  () => {
    if (!waitingForFarm.value) syncLocation()
  },
  { immediate: true },
)

onBeforeUnmount(() => window.removeEventListener('hashchange', syncLocation))
watch(isMobile, (value) => {
  if (!value) mobileNavOpen.value = false
})

function logoutPreview() {
  mobileNavOpen.value = false
  configurationTab.value = 'project'
  signInError.value = ''
  signInPassword.value = ''
  account.signOut()
}
const lastTaskTab = ref<TaskConfigTab>(taskTab.value)
watch(taskTab, (tab) => {
  if (menu.value === 'TaskConfig') lastTaskTab.value = tab
})
function navigate(id: WorkspaceId, page: PageId, tab: TaskConfigTab = lastTaskTab.value) {
  const path = `#/${id}/${page}${page === 'TaskConfig' ? '/' + tab : ''}`
  if (window.location.hash !== path) window.history.pushState(null, '', path)
  syncLocation()
}
function selectTaskTab(value: string | number) {
  const tab = taskConfigTabs.find(([key]) => key === value)?.[0]
  if (tab) navigate('admin', 'TaskConfig', tab)
}
function selectWorkspace(value: string | number | boolean) {
  const target = workspaces.find(({ id }) => id === value)
  if (!target || target.id === workspace.value.id || (farmLocked.value && target.id !== 'admin'))
    return
  lastPage[workspace.value.id] = menu.value
  navigate(target.id, lastPage[target.id] ?? defaultPage(target))
}
function selectMenu(page: PageId) {
  if (!previewPageAvailable(workspace.value.id, page, !farmLocked.value)) return
  navigate(
    workspace.value.id,
    WORKBENCH_MOCK && workspace.value.id === 'admin' && page === 'Pipeline' ? 'Storage' : page,
  )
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
        <WorkspaceDock
          v-if="!isMobile"
          :active="workspace.id"
          :farm-locked="farmLocked"
          @select="selectWorkspace"
        />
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
            :disabled="farmLocked && item.id !== 'admin'"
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
        <nav class="workspace-nav-scroll" :aria-label="`${workspace.label}菜单`">
          <WorkspaceMenu
            :workspace="workspace"
            :active="menu"
            :farm-locked="farmLocked"
            @select="selectMenu"
          />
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
        <el-skeleton v-if="waitingForFarm" :rows="3" animated />
        <section v-else class="content">
          <WorkbenchHeader
            v-if="inTasks && WORKBENCH_MOCK"
            compact
            class="governance-heading"
            title="数据治理"
            description="查看风场数据资产、质量、血缘与审计记录。"
          />
          <el-tabs
            v-if="inTasks"
            :model-value="menu"
            aria-label="数据治理视图"
            @tab-change="selectMenu($event as PageId)"
          >
            <el-tab-pane
              v-for="[key, label] in governanceTabs"
              :key="key"
              :label="label"
              :name="key"
            />
          </el-tabs>
          <template v-if="menu === 'Overview' && WORKBENCH_MOCK">
            <el-skeleton v-if="settingsPending" :rows="3" animated />
            <SystemOverviewPage
              v-else-if="activeSite || nativeActive"
              :key="
                JSON.stringify([activeSite, configStore.systemInfo.siteId.trim(), nativeActive])
              "
              :site-id="activeSite"
              :seeded="!nativeActive && activeSite === configStore.systemInfo.siteId.trim()"
            />
            <el-card v-else shadow="never">
              <el-empty description="尚未配置风场">
                <el-button type="primary" class="app-primary-action" @click="openSiteConfig">{{
                  WORKBENCH_MOCK ? '前往基本配置' : '前往系统配置'
                }}</el-button>
              </el-empty>
            </el-card>
          </template>
          <SiteDiagnosticsPage
            v-else-if="siteScoped && WORKBENCH_MOCK"
            :key="activeSite"
            :site-id="activeSite"
          />
          <template v-else-if="siteScoped">
            <component :is="legacyPage" v-if="activeSite && legacyPage" :key="activeSite" />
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
              <h1 class="app-section-title">{{ WORKBENCH_MOCK ? '基本配置' : '系统配置' }}</h1>
              <p v-if="WORKBENCH_MOCK" class="app-body">
                管理当前风场的项目、类型与分组、测点和设备实例。
              </p>
            </header>
            <el-tabs v-model="configurationTab" aria-label="配置视图">
              <el-tab-pane :label="WORKBENCH_MOCK ? '项目设定' : '项目配置'" name="project" lazy>
                <ProjectSettingsPage
                  v-if="WORKBENCH_MOCK && configurationTab === 'project'"
                  v-model="activeSite"
                  :farms="windFarms"
                  :base-id="configStore.systemInfo.siteId.trim()"
                />
                <ConfigPage v-else-if="!WORKBENCH_MOCK" />
              </el-tab-pane>
              <el-tab-pane
                v-if="WORKBENCH_MOCK"
                label="数据字典"
                name="dictionary"
                :disabled="farmLocked"
                lazy
              >
                <NativeConfigTable
                  v-if="nativeActive && configurationTab === 'dictionary'"
                  :tables="dictionaries"
                />
                <el-empty
                  v-else
                  description="先到项目设定打开或新建原生配置库，维护业务点、单位和物理量。"
                  :image-size="52"
                >
                  <el-button type="primary" plain @click="openSiteConfig">前往项目设定</el-button>
                </el-empty>
              </el-tab-pane>
              <el-tab-pane
                v-if="WORKBENCH_MOCK"
                label="类型与分组"
                name="device-types"
                :disabled="farmLocked"
                lazy
              >
                <NativeConfigTable
                  v-if="nativeActive && configurationTab === 'device-types'"
                  :tables="['dev_model', 'dev_group']"
                />
                <ConfigDraftEditor
                  v-else-if="configurationTab === 'device-types'"
                  :key="activeSite"
                  :farm="activeSite"
                  :base="configStore.systemInfo.siteId.trim()"
                  :tables="['device_types', 'device_models', 'point_groups', 'device_groups']"
                />
              </el-tab-pane>
              <el-tab-pane
                v-if="WORKBENCH_MOCK"
                label="测点配置"
                name="points"
                :disabled="farmLocked"
                lazy
              >
                <NativeConfigTable
                  v-if="nativeActive && configurationTab === 'points'"
                  :tables="nativePoints"
                />
                <template v-else-if="configurationTab === 'points'">
                  <ConfigDraftEditor
                    :key="activeSite"
                    :farm="activeSite"
                    :base="configStore.systemInfo.siteId.trim()"
                    :tables="['point_tables']"
                    drill-points
                  />
                </template>
              </el-tab-pane>
              <el-tab-pane
                v-if="WORKBENCH_MOCK"
                label="设备实例"
                name="devices"
                :disabled="farmLocked"
                lazy
              >
                <NativeConfigTable
                  v-if="nativeActive && configurationTab === 'devices'"
                  :tables="['inst_device']"
                />
                <template v-else-if="configurationTab === 'devices'">
                  <ConfigDraftEditor
                    :key="activeSite"
                    :farm="activeSite"
                    :base="configStore.systemInfo.siteId.trim()"
                    :tables="['instances']"
                  />
                </template>
              </el-tab-pane>
            </el-tabs>
          </section>
          <section
            v-else-if="WORKBENCH_MOCK && menu === 'TaskConfig'"
            class="configuration-workspace"
          >
            <header class="configuration-heading">
              <h1 class="app-section-title">任务配置</h1>
            </header>
            <el-tabs :model-value="taskTab" aria-label="任务配置视图" @tab-change="selectTaskTab">
              <el-tab-pane label="采集任务" name="collect" lazy>
                <NativeConfigTable
                  v-if="nativeActive && taskTab === 'collect'"
                  :tables="[taskTable.collect]"
                />
                <template v-else-if="taskTab === 'collect'">
                  <ConfigDraftEditor
                    :key="activeSite"
                    :farm="activeSite"
                    :base="configStore.systemInfo.siteId.trim()"
                    :tables="['collector_tasks', 'collector_routes']"
                  />
                  <el-collapse
                    v-if="activeSite && activeSite === configStore.systemInfo.siteId.trim()"
                  >
                    <el-collapse-item title="查看当前示例采集工作台（与 SQLite 草稿分开）"
                      ><TasksPage
                    /></el-collapse-item>
                  </el-collapse>
                </template>
              </el-tab-pane>
              <el-tab-pane label="分发任务" name="delivery" lazy>
                <NativeConfigTable
                  v-if="nativeActive && taskTab === 'delivery'"
                  :tables="[taskTable.delivery]"
                />
                <template v-else-if="taskTab === 'delivery'">
                  <ConfigDraftEditor
                    :key="activeSite"
                    :farm="activeSite"
                    :base="configStore.systemInfo.siteId.trim()"
                    :tables="['delivery_tasks']"
                  />
                  <el-collapse
                    v-if="activeSite && activeSite === configStore.systemInfo.siteId.trim()"
                  >
                    <el-collapse-item title="查看当前示例分发工作台（与 SQLite 草稿分开）"
                      ><SinksPage
                    /></el-collapse-item>
                  </el-collapse>
                </template>
              </el-tab-pane>
              <el-tab-pane
                v-for="[key, label] in taskConfigTabs.slice(2)"
                :key="key"
                :label="label"
                :name="key"
                lazy
              >
                <NativeConfigTable
                  v-if="
                    nativeActive &&
                    taskTab === key &&
                    taskTab !== 'collect' &&
                    taskTab !== 'delivery'
                  "
                  :tables="[taskTable[taskTab]]"
                />
                <NativeTaskPreview
                  v-else-if="taskTab === key && taskTab !== 'collect' && taskTab !== 'delivery'"
                  :farm="activeSite"
                  :kind="taskTab"
                />
              </el-tab-pane>
            </el-tabs>
          </section>
          <SettingsPage
            v-else-if="menu === 'Settings'"
            v-model:wind-farm="activeSite"
            :wind-farms="windFarms"
          />
          <div
            v-else-if="
              WORKBENCH_MOCK &&
              seededSiteView &&
              (!activeSite || activeSite !== configStore.systemInfo.siteId.trim())
            "
            class="workbench-stack admin-compact-stack"
          >
            <WorkbenchHeader
              v-if="['benefits', 'energy', 'analysis'].includes(workspace.id)"
              compact
              :title="workspacePageTitle"
            />
            <el-card shadow="never">
              <el-empty
                :description="
                  activeSite ? '当前风场暂无此视图的 Mock 数据' : '请先在基本配置选择风场'
                "
                :image-size="60"
              />
            </el-card>
          </div>
          <component :is="legacyPage" v-else-if="legacyPage" />
          <UserManagementPage v-else-if="menu === 'Users'" />
          <AuditDataPage v-else-if="menu === 'Audit'" />
          <DataGovernanceAudit v-else-if="menu === 'DataAudit'" />
          <AdminWorkbenchPage v-else-if="adminSection" :section="adminSection" />
          <DeviceOverviewPage
            v-else-if="menu === 'DeviceMonitor' && WORKBENCH_MOCK"
            :key="activeSite"
            :farm="activeSite"
            :seeded="!!activeSite && activeSite === configStore.systemInfo.siteId.trim()"
          />
          <DeviceMonitorPage
            v-else-if="menu === 'DeviceMonitor'"
            :key="activeSite"
            :site-id="activeSite"
          />
          <DataLineagePreview
            v-else-if="WORKBENCH_MOCK && menu === 'DataLineage'"
            :key="activeSite"
            :site-id="activeSite"
            :seeded="!!activeSite && activeSite === configStore.systemInfo.siteId.trim()"
          />
          <PipelinePage v-else-if="menu === 'Pipeline'" @navigate="selectMenu" />
          <StorageWorkbenchPage
            v-else-if="menu === 'Storage'"
            :key="activeSite"
            :site-id="activeSite"
            :seeded="!!activeSite && activeSite === configStore.systemInfo.siteId.trim()"
          />
          <EnergyParametersPage
            v-else-if="menu === 'EnergyParameters'"
            :key="activeSite"
            :farm="activeSite"
          />
          <EnergyWorkbenchPage
            v-else-if="energySection"
            :key="'energy:' + activeSite"
            :section="energySection"
            :farm="activeSite"
            :seeded="!!activeSite && activeSite === configStore.systemInfo.siteId.trim()"
          />
          <DataExplorePage
            v-else-if="menu === 'Explore'"
            :key="activeSite"
            :farm="activeSite"
            :seeded="!!activeSite && activeSite === configStore.systemInfo.siteId.trim()"
          />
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
          <WorkspacePlaceholderPage
            v-else-if="preview"
            :title="preview[0]"
            :description="preview[1]"
            :empty-message="preview[2]"
          />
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
      <nav class="workspace-nav-scroll" :aria-label="`${workspace.label}菜单`">
        <WorkspaceMenu
          :workspace="workspace"
          :active="menu"
          :farm-locked="farmLocked"
          @select="selectMenu"
        />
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
