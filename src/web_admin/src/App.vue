<script setup lang="ts">
import ConfigurationHint from './components/workbench/ConfigurationHint.vue'
import { useQuery } from '@tanstack/vue-query'
import { getConfigCounts } from './native-config/database'
import FeedbackStack from './components/workbench/FeedbackStack.vue'
import { notices } from './composables/feedback'
import { confirmLeave } from './composables/useEditGuard'
import recipe from './styles/theme.json'
import { darkTheme, toggleTheme } from './composables/theme'
import { Expand, Fold, Sunny, Moon } from '@element-plus/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ConfigRelationshipMap from './native-config/ConfigRelationshipMap.vue'
import {
  initializeNative,
  nativeError,
  resetNative,
  nativeDraft,
  nativeFarm,
  nativeMode,
  nativeReady,
  selectNativeFarm,
  projectFarms,
} from './native-config/store'
import SystemOverviewPage from './pages/SystemOverviewPage.vue'
import DevicesPage from './pages/DevicesPage.vue'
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
import TaskFlowMap from './components/workbench/TaskFlowMap.vue'
import WorkbenchHeader from './components/workbench/WorkbenchHeader.vue'
import ProjectSettingsPage from './pages/ProjectSettingsPage.vue'
import LogsPage from './pages/LogsPage.vue'
import AdminWorkbenchPage from './pages/AdminWorkbenchPage.vue'

import StorageWorkbenchPage from './pages/StorageWorkbenchPage.vue'
import EnergyParametersPage from './pages/EnergyParametersPage.vue'
import EvaluationPage from './pages/EvaluationPage.vue'
import EnergyWorkbenchPage from './pages/EnergyWorkbenchPage.vue'
import DataExplorePage from './pages/DataExplorePage.vue'
import ExplorationWorkspacePage from './pages/ExplorationWorkspacePage.vue'
import WorkspacePlaceholderPage from './pages/WorkspacePlaceholderPage.vue'
import AssistantPanel from './components/workbench/AssistantPanel.vue'
import WorkspaceAccount from './components/workbench/WorkspaceAccount.vue'
import DataGovernanceAudit from './pages/DataGovernanceAudit.vue'
import { useAuditAttempt } from './composables/useAuditAttempt'
import { audit } from './api/audit'
import { feedback } from './composables/feedback'
import AuditDataPage from './pages/AuditDataPage.vue'
import UserManagementPage from './pages/UserManagementPage.vue'
import { useSession } from './stores/session'
import WorkspaceDock from './components/workbench/WorkspaceDock.vue'
import WorkspaceMenu from './components/workbench/WorkspaceMenu.vue'
import SiteDiagnosticsPage from './pages/SiteDiagnosticsPage.vue'
import { workingDatabase } from './native-config/store'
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
  taskConfigTabs,
  workspacePreview,
  workspaces,
} from './domain/workspaces'
import type { PageId, TaskConfigTab, WorkspaceId } from './domain/workspaces'

const configStore = useConfigStore()
const account = useSession()
const nativeActive = computed(() => nativeMode.value && !!nativeDraft.value)
const signedOut = computed(() => !account.current)
async function start() {
  await account.load()
  if (account.current) await initializeNative(account.preferredFarm)
}
void start()
const { isMobile } = useViewport()
const readLocation = (): ReturnType<typeof resolveAdminPreviewLocation> =>
  resolveAdminPreviewLocation(window.location.hash)
const location = ref(readLocation())
const mobileNavOpen = ref(false)
const themeAction = computed(() => (darkTheme.value ? '切换到浅色主题' : '切换到深色主题'))
const sidebarVisible = ref(!recipe.sideInitial)
const topMenu = computed(() => !isMobile.value && recipe.layout === 3)
const leftDock = recipe.dockPos === 3 || (!recipe.dockPos && recipe.layout === 4)
const topAccount = computed(
  () => isMobile.value || !sidebarVisible.value || topMenu.value || !recipe.accountAt,
)
const signInId = ref('')
const signInPassword = ref('')
const signInError = ref('')
const signInBusy = ref(false)
const sidebarOpen = computed(() => (isMobile.value ? mobileNavOpen.value : sidebarVisible.value))
function toggleSidebar() {
  if (isMobile.value) mobileNavOpen.value = !mobileNavOpen.value
  else sidebarVisible.value = !sidebarVisible.value
}
async function signIn() {
  if (signInBusy.value) return
  signInBusy.value = true
  signInError.value = ''
  try {
    await account.signIn(signInId.value.trim(), signInPassword.value)
    await initializeNative(account.preferredFarm)
    signInPassword.value = ''
  } catch (cause) {
    signInError.value = cause instanceof Error ? cause.message : '登录失败。'
  } finally {
    signInBusy.value = false
  }
}

const configTabFor = (tab: typeof location.value.configurationTab) => (tab ? 'map' : 'project')
const configurationTab = ref(configTabFor(location.value.configurationTab))
const legacyMapNodes = { 'device-types': 'models', points: 'tables', devices: 'devices' }
const mapInitial = computed(() =>
  location.value.configurationTab === 'map'
    ? location.value.node
    : location.value.configurationTab
      ? legacyMapNodes[location.value.configurationTab]
      : '',
)
const taskTab = computed(() => location.value.taskTab ?? 'collect')
const lastPage: Partial<Record<WorkspaceId, PageId>> = {}
const workspace = computed(() => location.value.workspace)
const menu = computed(() => location.value.page)
const governanceTabs = governancePages
const inTasks = computed(() => governanceTabs.some(([key]) => key === menu.value))

const auditAttempt = useAuditAttempt()
const governanceSection = computed(() => {
  if (menu.value === 'Config') {
    if (configurationTab.value === 'map') return '基本配置'
  }
  if (menu.value === 'TaskConfig') return taskConfigTabs.find(([key]) => key === taskTab.value)?.[1]
  return governanceTabs.find(([key]) => key === menu.value && key !== 'DataAudit')?.[1]
})
const governanceEdits: Promise<string | undefined>[] = []
{
  configStore.$onAction(({ name, after }) => {
    if (name === 'mutate' && governanceSection.value) {
      const record = auditAttempt('提交配置修改', governanceSection.value, '修改', '数据治理')
      after(() => {
        const id = record('待核对')
        governanceEdits.push(id)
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
const preview = computed(() => workspacePreview(menu.value))
const windFarms = projectFarms
const switchingFarm = ref(false)
const savingTheme = ref(false)
async function changeTheme() {
  if (savingTheme.value) return
  toggleTheme()
  savingTheme.value = true
  try {
    await account.savePreference({ theme: darkTheme.value ? 'dark' : 'light' })
  } catch {
    feedback.error('主题已在本机切换，账号偏好同步失败。')
  } finally {
    savingTheme.value = false
  }
}
async function switchFarm(id: string) {
  if (
    switchingFarm.value ||
    id === nativeFarm.value ||
    (id && !windFarms.value.some((f) => f.id === id))
  )
    return
  const before = workingDatabase.value
  const previous = nativeFarm.value
  switchingFarm.value = true
  try {
    if (!(await confirmLeave())) return
    if (configStore.dirty || configStore.saving) throw Error('请先完成当前配置保存。')
    const unchanged = () => before === workingDatabase.value && previous === nativeFarm.value
    if (!unchanged()) throw Error('工作库已更新，请重新选择风场。')
    await account.savePreference({ farm_id: id || null })
    if (!unchanged()) throw Error('工作库已更新，请重新核对当前风场。')
    selectNativeFarm(id)
  } catch (e) {
    feedback.error(e instanceof Error ? e.message : '风场切换失败。')
  } finally {
    switchingFarm.value = false
  }
}
const activeSite = computed({
  get: () => nativeFarm.value,
  set: (id: string) => void switchFarm(id ?? ''),
})
const activeFarmName = computed(
  () => windFarms.value.find((f) => f.id === activeSite.value)?.name || activeSite.value,
)
const farmLocked = computed(() => !activeSite.value)
const waitingForFarm = computed(() => !nativeReady.value)
const siteScoped = computed(() => menu.value === 'Debug')
const { connecting, apiError, retry, settingsPending } = useServerSnapshot(
  computed(() => !signedOut.value && (!siteScoped.value || Boolean(activeSite.value))),
  computed(() => !signedOut.value),
)
function setConfigTab(tab: string | number) {
  if (menu.value !== 'Config') return
  const path = !farmLocked.value && tab === 'map' ? '#/admin/Config/map' : '#/admin/Config'
  if (window.location.hash !== path) window.location.hash = path
  else syncLocation()
}
function openSiteConfig() {
  configurationTab.value = 'project'
  navigate('admin', 'Config')
}
const syncLocation = () => {
  const guarded = nativeReady.value
    ? previewRoute(window.location.hash, !farmLocked.value)
    : undefined
  const next = guarded?.target ?? readLocation()

  if (guarded?.redirect) window.history.replaceState(null, '', '#/admin/Config')
  if (farmLocked.value) configurationTab.value = 'project'
  else if (next.page === 'Config') configurationTab.value = configTabFor(next.configurationTab)
  acceptedHash = window.location.hash
  location.value = next
  lastPage[workspace.value.id] = menu.value
  mobileNavOpen.value = false
}
let acceptedHash = window.location.hash
async function followHash() {
  const path = window.location.hash
  if (path === acceptedHash) return
  const allowed = await confirmLeave()
  if (path !== window.location.hash) return
  if (!allowed) {
    window.history.replaceState(
      null,
      '',
      acceptedHash || window.location.pathname + window.location.search,
    )
    return
  }
  syncLocation()
}
onMounted(() => window.addEventListener('hashchange', followHash))
watch(
  [waitingForFarm, farmLocked],
  () => {
    if (!waitingForFarm.value) syncLocation()
  },
  { immediate: true },
)

onBeforeUnmount(() => window.removeEventListener('hashchange', followHash))
watch(isMobile, (value) => {
  if (!value) mobileNavOpen.value = false
})

async function logout() {
  if (!(await confirmLeave())) return
  mobileNavOpen.value = false
  configurationTab.value = 'project'
  signInError.value = ''
  signInPassword.value = ''
  notices.value = []
  try {
    await account.signOut()
    resetNative()
  } catch (e) {
    feedback.error(e instanceof Error ? e.message : '退出失败')
  }
}
function navigate(id: WorkspaceId, page: PageId, tab?: TaskConfigTab) {
  const path = '#/' + id + '/' + page + (page === 'TaskConfig' && tab ? '/' + tab : '')
  if (window.location.hash !== path) window.location.hash = path
  else syncLocation()
}
function selectTaskTab(value?: TaskConfigTab) {
  navigate('admin', 'TaskConfig', value)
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
    workspace.value.id === 'admin' && page === 'Pipeline' ? 'Storage' : page,
  )
}

const legacyPages = {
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
} as const
const energySection = computed(() =>
  Object.prototype.hasOwnProperty.call(energyPages, menu.value)
    ? energyPages[menu.value as keyof typeof energyPages]
    : undefined,
)
// Only intercept pages whose data source actually requires a configured device.
const checkDevices = computed(
  () =>
    nativeActive.value &&
    !!activeSite.value &&
    (menu.value === 'DeviceMonitor' ||
      !!energySection.value ||
      (workspace.value.id === 'analysis' && menu.value !== 'Explore') ||
      menu.value === 'DataLineage'),
)
const deviceScope = useQuery({
  queryKey: computed(
    () => ['configured-devices', nativeDraft.value?.hash, activeSite.value] as const,
  ),
  enabled: checkDevices,
  queryFn: async ({ queryKey: [, hash, farm] }) => {
    const file = nativeDraft.value
    if (!file || file.hash !== hash) throw Error('工作库已变化，请重新读取。')
    return getConfigCounts(file, ['inst_device', 'dev_group'], farm)
  },
  retry: false,
  staleTime: Infinity,
})
</script>

<template>
  <FeedbackStack />
  <el-skeleton v-if="account.loading" :rows="6" animated />
  <el-result v-else-if="account.error" icon="error" title="无法获取会话" :sub-title="account.error"
    ><template #extra><el-button @click="start">重试</el-button></template></el-result
  >
  <main v-else-if="signedOut" class="preview-signed-out">
    <el-card shadow="never">
      <el-empty description="登录 Wind Hub">
        <el-form label-position="top" @submit.prevent="signIn" class="preview-signin-form">
          <el-form-item label="账号"
            ><el-input v-model="signInId" autocomplete="username" maxlength="128"
          /></el-form-item>
          <el-form-item v-if="account.passwordRequired" label="登录密码">
            <el-input v-model="signInPassword" type="password" autocomplete="off" maxlength="64" />
          </el-form-item>
          <el-alert
            v-if="signInError"
            type="error"
            :title="signInError"
            :closable="false"
            show-icon
          />
          <el-button type="primary" native-type="submit" :loading="signInBusy">登录</el-button>
        </el-form>
      </el-empty>
    </el-card>
  </main>
  <el-container
    v-else
    direction="vertical"
    class="app-shell"
    :data-layout="recipe.layout"
    :style="{ '--wh-r': [0, 9, 20][recipe.corner] + 'px' }"
    :data-dock="leftDock ? 3 : recipe.dockPos"
    :data-labels="recipe.dockLabels"
    :data-dock-style="recipe.dockStyle"
    :data-mark="recipe.navMark"
    :data-side-scroll="recipe.sideBar"
    :data-body-scroll="recipe.bodyBar"
    :data-account-size="recipe.accountSize"
  >
    <div class="workbench-top">
      <el-header class="app-header workbench-header">
        <div class="header-title">
          <el-button
            v-if="!topMenu"
            :aria-label="sidebarOpen ? '隐藏侧栏' : '显示侧栏'"
            :title="sidebarOpen ? '隐藏侧栏' : '显示侧栏'"
            :aria-expanded="sidebarOpen"
            :icon="sidebarOpen ? Fold : Expand"
            text
            class="sidebar-toggle"
            @click="toggleSidebar"
          />
          <b>wind-hub</b>
          <span v-if="activeFarmName" class="farm-name" :title="activeFarmName">{{
            activeFarmName
          }}</span>
        </div>
        <WorkspaceDock
          v-if="!isMobile && !leftDock"
          :active="workspace.id"
          :farm-locked="farmLocked"
          @select="selectWorkspace"
        />
        <div class="workbench-header-status">
          <el-tag v-if="account.label" type="info" effect="plain">{{ account.label }}</el-tag>
          <el-popover v-if="apiError" trigger="click" placement="bottom-end" :width="280">
            <template #reference
              ><el-button type="danger" text aria-label="查看连接异常">离线</el-button></template
            >
            <p role="alert">{{ apiError }}</p>
            <el-button @click="retry">重试</el-button>
          </el-popover>
          <el-tag v-else-if="!isMobile && connecting" type="warning">连接中</el-tag>
          <el-button
            class="theme-toggle"
            circle
            text
            :aria-label="themeAction"
            :title="themeAction"
            :icon="darkTheme ? Sunny : Moon"
            :disabled="savingTheme"
            @click="changeTheme"
          />
          <div id="top-account" v-show="topAccount" />
          <AssistantPanel :mobile="isMobile" />
        </div>
      </el-header>

      <WorkspaceMenu
        v-if="topMenu"
        horizontal
        :workspace="workspace"
        :active="menu"
        :farm-locked="farmLocked"
        @select="selectMenu"
      />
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
      <WorkspaceDock
        v-if="leftDock && !isMobile"
        vertical
        :active="workspace.id"
        :farm-locked="farmLocked"
        @select="selectWorkspace"
      />
      <el-aside
        v-show="sidebarVisible"
        v-if="!isMobile && !topMenu"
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
        <div id="side-account" v-show="!topAccount" />
      </el-aside>
      <Teleport defer :to="topAccount ? '#top-account' : '#side-account'"
        ><WorkspaceAccount @logout="logout"
      /></Teleport>
      <el-main
        :inert="switchingFarm"
        :aria-busy="switchingFarm"
        class="app-main"
        tabindex="0"
        aria-label="工作区内容"
      >
        <el-skeleton v-if="waitingForFarm" :rows="3" animated />
        <el-result
          v-else-if="
            nativeError && !workingDatabase && !['Users', 'Audit', 'Overview'].includes(menu)
          "
          icon="error"
          title="无法加载工作库"
          :sub-title="nativeError"
          ><template #extra
            ><el-button @click="initializeNative(account.preferredFarm)">重试</el-button></template
          ></el-result
        >
        <section v-else class="content">
          <p v-if="account.notice && activeSite" class="sample-source">
            {{ activeSite }} · {{ account.notice }}
          </p>
          <WorkbenchHeader
            v-if="inTasks"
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
          <el-skeleton v-if="checkDevices && deviceScope.isPending.value" :rows="3" animated />
          <el-result
            v-else-if="checkDevices && deviceScope.isError.value"
            icon="error"
            title="无法读取设备配置"
            :sub-title="deviceScope.error.value?.message"
            ><template #extra
              ><el-button @click="deviceScope.refetch()">重试</el-button></template
            ></el-result
          >
          <ConfigurationHint
            v-else-if="checkDevices && deviceScope.data.value?.inst_device === 0"
            :message="
              deviceScope.data.value.dev_group === 0
                ? '当前风场尚无设备实例，请先创建设备分组，再添加设备实例。'
                : '当前风场尚无设备实例。'
            "
            :to="deviceScope.data.value.dev_group === 0 ? 'groups' : 'devices'"
          />
          <template v-else-if="menu === 'Overview'">
            <el-skeleton v-if="settingsPending" :rows="3" animated />
            <SystemOverviewPage
              v-else-if="activeSite || nativeActive || nativeError"
              :key="
                JSON.stringify([activeSite, configStore.systemInfo.siteId.trim(), nativeActive])
              "
              :site-id="activeSite"
            />
            <el-card v-else shadow="never">
              <el-empty description="尚未配置风场">
                <el-button type="primary" class="app-primary-action" @click="openSiteConfig">{{
                  '前往基本配置'
                }}</el-button>
              </el-empty>
            </el-card>
          </template>
          <SiteDiagnosticsPage v-else-if="siteScoped" :key="activeSite" :site-id="activeSite" />
          <section v-else-if="menu === 'Config'" class="configuration-workspace">
            <header class="configuration-heading">
              <h1 class="app-section-title">基本配置</h1>
              <p class="app-body">管理当前风场的项目、类型与分组、测点和设备实例。</p>
            </header>
            <el-tabs v-model="configurationTab" aria-label="配置视图" @tab-change="setConfigTab">
              <el-tab-pane label="项目设定" name="project" lazy>
                <ProjectSettingsPage
                  v-if="configurationTab === 'project'"
                  v-model="activeSite"
                  :farms="windFarms"
                />
              </el-tab-pane>
              <el-tab-pane label="配置关系图" name="map" :disabled="farmLocked" lazy>
                <ConfigRelationshipMap
                  v-if="!farmLocked && configurationTab === 'map'"
                  :farm="activeSite"
                  :base="configStore.systemInfo.siteId.trim()"
                  :native="nativeActive"
                  :initial="mapInitial"
                />
              </el-tab-pane>
            </el-tabs>
          </section>
          <section v-else-if="menu === 'TaskConfig'" class="configuration-workspace">
            <header class="configuration-heading">
              <h1 class="app-section-title">任务管理</h1>
            </header>
            <TaskFlowMap
              :farm="activeSite"
              :base="configStore.systemInfo.siteId.trim()"
              :native="nativeActive"
              :task="location.taskTab"
              :outputs="location.outputs"
              @choose="selectTaskTab"
            />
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
          <AdminWorkbenchPage v-else-if="adminSection" :key="activeSite" :farm="activeSite" :section="adminSection" />
          <DeviceOverviewPage
            v-else-if="menu === 'DeviceMonitor'"
            :key="activeSite"
            :farm="activeSite"
          />
          <DataLineagePreview
            v-else-if="menu === 'DataLineage'"
            :key="activeSite"
            :site-id="activeSite"
          />
          <StorageWorkbenchPage
            v-else-if="menu === 'Storage'"
            :key="activeSite"
            :site-id="activeSite"
          />
          <EnergyParametersPage
            :version="nativeDraft?.hash"
            v-else-if="menu === 'EnergyParameters'"
            :key="activeSite"
            :farm="activeSite"
          />
          <EvaluationPage
            v-else-if="menu === 'EnergyResults' && activeSite"
            :key="activeSite"
            :farm="activeSite"
          />
          <EnergyWorkbenchPage
            v-else-if="energySection"
            :key="'energy:' + activeSite"
            :section="energySection"
            :farm="activeSite"
          />
          <DataExplorePage v-else-if="menu === 'Explore'" :key="activeSite" :farm="activeSite" />
          <ExplorationWorkspacePage
            v-else-if="workspace.id === 'analysis'"
            :page="menu"
            :key="activeSite"
            :farm="activeSite"
            @navigate="selectMenu"
          />
          <OperatingBenefitsPage
            v-else-if="benefit"
            :title="benefit[1]"
            :description="benefit[2]"
            @explore="navigate('analysis', 'Explore')"
          />
          <WorkspacePlaceholderPage
            v-else-if="preview"
            :title="preview[0]"
            :description="preview[1]"
            :empty-message="preview[2]"
            :action="workspace.id === 'monitoring' ? '查看设备总览' : '查看数据工作台'"
            @open="
              workspace.id === 'monitoring'
                ? navigate('monitoring', 'DeviceMonitor')
                : navigate('analysis', 'Explore')
            "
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
