<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { readAll } from '../api/pages'
import { resource } from '../api/resource'
import { useEditGuard, confirmChange } from '../composables/useEditGuard'
import { useTableViewport } from '../composables/useTableViewport'
import TablePager from '../components/workbench/TablePager.vue'
import { computed, ref, watch } from 'vue'
import { feedback } from '../composables/feedback'

import { Plus } from '@element-plus/icons-vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { workingDatabase } from '../native-config/store'
import type { AdminUser } from '../domain/admin'

import { useViewport } from '../composables/useViewport'
import { useSession } from '../stores/session'
const session = useSession()
const { isDesktop, isMobile } = useViewport()
const request = useQuery({
  queryKey: ['admin', 'users'],
  queryFn: ({ signal }) => readAll<AdminUser>('users', signal),
  retry: false,
  gcTime: 0,
})
const users = computed(() => request.data.value ?? [])
const query = ref('')
const editOpen = ref(false)
const existing = ref(false)
const error = ref('')
const password = ref('')
const saving = ref(false)
const freshUser = (): AdminUser => ({
  id: '',
  name: '',
  phone: '',
  email: '',
  role: '只读用户',
  enabled: true,
})
const draft = ref(freshUser())
const list = computed(() => {
  const term = query.value.trim().toLowerCase()
  return users.value.filter((user) =>
    [user.id, user.name, user.role].some((text) => text.toLowerCase().includes(term)),
  )
})
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
watch(query, () => (page.value = 1))
const tableRows = computed(() =>
  list.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
const original = ref(freshUser())
const mayClose = useEditGuard(
  '用户资料',
  () =>
    editOpen.value &&
    (!!password.value || JSON.stringify(draft.value) !== JSON.stringify(original.value)),
)
async function closeEdit() {
  if (!saving.value && (await mayClose())) {
    editOpen.value = false
    password.value = ''
  }
}
function edit(user?: AdminUser) {
  existing.value = Boolean(user)
  draft.value = user ? { ...user } : freshUser()
  original.value = { ...draft.value }
  password.value = ''
  error.value = ''
  editOpen.value = true
}
async function save() {
  if (saving.value) return
  saving.value = true
  try {
    const input = { ...draft.value }
    const before = original.value
    if (
      existing.value &&
      JSON.stringify(users.value.find((user) => user.id === input.id)) !== JSON.stringify(before)
    )
      throw Error('账号已变化，请重新打开并核对。')
    const patch = Object.fromEntries(
      Object.entries(input).filter(
        ([k, v]) => k !== 'id' && (!existing.value || before[k as keyof AdminUser] !== v),
      ),
    )
    if (password.value) patch.password = password.value
    if (!Object.keys(patch).length) {
      editOpen.value = false
      return
    }
    if (existing.value)
      await resource(
        `users/${encodeURIComponent(input.id)}`,
        { ...patch, version: before.version },
        undefined,
        'PATCH',
      )
    else await resource('users', patch)
    if (input.id === session.current?.id)
      await session.refresh().catch(() => feedback.warning('用户已保存，请刷新个人信息。'))
    const refreshed = await request.refetch()
    password.value = ''
    editOpen.value = false
    if (refreshed.isError) feedback.error('用户已保存，刷新列表失败。')
    else feedback.success('用户已保存')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '保存失败。'
  } finally {
    saving.value = false
  }
}

const target = ref<AdminUser>()
const grantsOpen = ref(false)
const role = ref('')
const farms = ref<string[]>([])
const roles = useQuery({
  queryKey: ['admin', 'roles'],
  queryFn: ({ signal }) => readAll<{ id: string; name: string }>('roles', signal),
  retry: false,
})
const farmChoices = computed(() => workingDatabase.value?.farms ?? [])
const grantsModified = computed(
  () =>
    target.value &&
    (role.value !== roles.data.value?.find((r) => r.name === target.value?.role)?.id ||
      JSON.stringify([...farms.value].sort()) !==
        JSON.stringify([...(target.value.farm_ids ?? [])].sort())),
)
const leaveGrants = useEditGuard('角色与风场授权', () => grantsOpen.value && !!grantsModified.value)
async function closeGrants() {
  if (!saving.value && (await leaveGrants())) grantsOpen.value = false
}
function manage(user: AdminUser) {
  if (user.id === session.current?.id) return
  target.value = user
  role.value = roles.data.value?.find((r) => r.name === user.role)?.id ?? ''
  farms.value = [...(user.farm_ids ?? [])]
  grantsOpen.value = true
}
async function applyAccess(mode: 'roles' | 'enabled') {
  const user = target.value
  if (!user || saving.value || user.id === session.current?.id) return
  saving.value = true
  try {
    const id = user.id
    const path = `users/${encodeURIComponent(id)}` as const
    if (mode === 'enabled' && !user.enabled)
      await resource(path, { enabled: true, version: user.version }, undefined, 'PATCH')
    else {
      const isRole = mode === 'roles'
      const title = isRole ? '更新授权' : '停用账号'
      const payload = isRole
        ? { version: user.version, role_ids: [role.value], farm_ids: [...farms.value].sort() }
        : { version: user.version, enabled: false }
      const check = await resource<{
        confirmation_id: string
        version: number
        targets: string[]
        expires_at: string
        farm_ids: string[]
      }>('confirmations', { action: isRole ? 'users.roles' : 'users.disable', id, payload })
      if (
        !check.confirmation_id ||
        check.version !== user.version ||
        check.targets.length !== 1 ||
        check.targets[0] !== id ||
        (isRole && JSON.stringify([...check.farm_ids].sort()) !== JSON.stringify(payload.farm_ids))
      )
        throw Error('核对范围已变化。')
      const description = isRole
        ? '角色由' +
          user.role +
          '变为' +
          roles.data.value?.find((r) => r.id === role.value)?.name +
          '，风场由 ' +
          (user.farm_ids?.join('、') || '无') +
          ' 变为 ' +
          (farms.value.join('、') || '无') +
          '。'
        : '此账号将无法登录。'
      if (!(await confirmChange(title + ' · ' + id, description + '已有授权会话将失效。', title)))
        return
      if (!grantsOpen.value || !(Date.parse(check.expires_at) > Date.now()))
        throw Error('核对单已过期。')
      await resource(
        `${path}${isRole ? '/roles' : ''}`,
        { ...payload, confirmation_id: check.confirmation_id },
        undefined,
        isRole ? 'PUT' : 'PATCH',
      )
    }
    grantsOpen.value = false
    const fresh = await request.refetch()
    if (fresh.isError) feedback.warning('操作已受理，请刷新账号列表核对。')
    else feedback.success('已更新账号 ' + id)
  } catch (e) {
    feedback.error((e as Error).message)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact title="用户管理" description="查看用户、角色与账号状态。" />
    <el-skeleton v-if="request.isLoading.value" animated />
    <el-result
      v-else-if="request.isError.value"
      icon="error"
      title="加载失败"
      :sub-title="request.error.value?.message"
    >
      <template #extra><el-button @click="request.refetch()">重试</el-button></template>
    </el-result>
    <WorkbenchPanel v-else compact title="用户列表" description="可按账号、姓名或角色筛选。">
      <template #actions>
        <el-input
          v-model="query"
          placeholder="搜索姓名、账号或角色"
          aria-label="搜索用户"
          clearable
          class="user-search"
        />
      </template>
      <div ref="tableViewport" class="app-fit-table">
        <el-table
          :height="tableHeight"
          show-overflow-tooltip
          empty-text="没有符合条件的用户"
          :data="tableRows"
          row-key="id"
          size="small"
          aria-label="用户列表"
        >
          <el-table-column
            prop="name"
            label="姓名"
            :min-width="isMobile ? 84 : 120"
            show-overflow-tooltip
          />
          <el-table-column prop="id" label="账号 ID" min-width="105" show-overflow-tooltip />
          <el-table-column v-if="!isMobile" prop="role" label="角色" min-width="95" />
          <el-table-column
            v-if="isDesktop"
            prop="phone"
            label="联系电话"
            min-width="105"
            show-overflow-tooltip
          />
          <el-table-column
            v-if="isDesktop"
            prop="email"
            label="联系邮箱"
            min-width="145"
            show-overflow-tooltip
          />
          <el-table-column label="状态" width="74">
            <template #default="{ row }"
              ><el-tag :type="row.enabled ? 'success' : 'info'" effect="plain">{{
                row.enabled ? '启用' : '停用'
              }}</el-tag></template
            >
          </el-table-column>
          <el-table-column label="操作" width="126">
            <template #default="{ row }">
              <el-button link type="primary" :aria-label="'编辑用户 ' + row.id" @click="edit(row)"
                >编辑</el-button
              >
              <el-button
                link
                type="primary"
                :disabled="row.id === session.current?.id"
                @click="manage(row)"
                >授权</el-button
              >
            </template>
          </el-table-column>
        </el-table>
        <div class="app-fit-table-footer">
          <el-button :icon="Plus" text type="primary" @click="edit()">新增用户</el-button>
          <TablePager
            automatic
            v-model:capacity="capacity"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="list.length"
          />
        </div>
      </div>
    </WorkbenchPanel>
  </div>
  <el-dialog
    v-model="editOpen"
    :before-close="closeEdit"
    append-to-body
    :title="existing ? '编辑用户' : '新增用户'"
    width="min(28rem, 94vw)"
  >
    <el-form id="admin-user-form" label-position="top" @submit.prevent="save">
      <el-form-item label="账号 ID"
        ><el-input :model-value="draft.id" readonly placeholder="保存后自动生成"
      /></el-form-item>
      <el-form-item label="姓名"><el-input v-model="draft.name" maxlength="32" /></el-form-item>
      <el-form-item label="登录密码"
        ><el-input
          v-model="password"
          type="password"
          autocomplete="new-password"
          maxlength="64"
          placeholder="编辑时留空不修改，请勿输入其他系统的密码"
      /></el-form-item>
      <el-form-item label="联系电话"
        ><el-input v-model="draft.phone" type="tel" maxlength="32"
      /></el-form-item>
      <el-form-item label="联系邮箱"
        ><el-input v-model="draft.email" type="email" maxlength="120"
      /></el-form-item>
      <el-form-item label="角色"><el-input :model-value="draft.role" readonly /></el-form-item>
      <p class="app-caption">角色、风场和启停状态请在列表的“授权”中管理。</p>
    </el-form>
    <template #footer>
      <p v-if="error" role="alert" class="user-error">{{ error }}</p>
      <div class="workbench-actions user-dialog-actions">
        <el-button @click="closeEdit">取消</el-button>
        <el-button form="admin-user-form" native-type="submit" type="primary" :loading="saving"
          >保存</el-button
        >
      </div>
    </template>
  </el-dialog>
  <el-dialog
    v-model="grantsOpen"
    append-to-body
    :before-close="closeGrants"
    width="min(32rem,94vw)"
    :title="'账号授权 · ' + target?.id"
  >
    <el-form v-if="target" label-position="top" :disabled="saving">
      <el-form-item label="角色"
        ><el-select v-model="role" aria-label="用户角色"
          ><el-option
            v-for="item in roles.data.value"
            :key="item.id"
            :label="item.name"
            :value="item.id" /></el-select
      ></el-form-item>
      <el-form-item label="授权风场"
        ><el-select v-model="farms" multiple filterable placeholder="未授权风场"
          ><el-option
            v-for="farm in farmChoices"
            :key="farm.id"
            :label="farm.name"
            :value="farm.id" /></el-select
      ></el-form-item>
      <p v-if="roles.error.value" role="alert">{{ roles.error.value.message }}</p>
      <p class="app-caption">空列表表示没有风场权限。账号启停与授权分开提交。</p>
    </el-form>
    <template #footer>
      <el-button
        :disabled="saving || !!grantsModified"
        :type="target?.enabled ? 'danger' : 'primary'"
        plain
        @click="applyAccess('enabled')"
        >{{ target?.enabled ? '停用账号' : '启用账号' }}</el-button
      >
      <el-button :disabled="saving" @click="closeGrants">取消</el-button>
      <el-button
        type="primary"
        :loading="saving"
        :disabled="!role || !grantsModified"
        @click="applyAccess('roles')"
        >更新授权</el-button
      >
    </template>
  </el-dialog>
</template>
<style scoped>
.user-search {
  width: min(100%, var(--app-field-width-md));
}
.user-error {
  color: var(--el-color-danger);
  margin: 0;
  text-align: start;
  overflow-wrap: anywhere;
  max-height: 15dvh;
  overflow: auto;
}
.user-dialog-actions {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
</style>
