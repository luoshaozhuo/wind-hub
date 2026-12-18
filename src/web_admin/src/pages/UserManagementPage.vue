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
import { accountRoles } from '../domain/admin'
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
    const changes = []
    if (input.role !== before.role) changes.push('角色从' + before.role + '变为' + input.role)
    if (before.enabled && !input.enabled) changes.push('停用后该账号将无法登录')
    if (
      changes.length &&
      !(await confirmChange('变更账号 ' + (input.id || input.name), changes.join('。'), '确认变更'))
    )
      return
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
      await resource('users/' + encodeURIComponent(input.id), patch, undefined, 'PATCH')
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
          <el-table-column label="操作" width="72">
            <template #default="{ row }">
              <el-button link type="primary" :aria-label="'编辑用户 ' + row.id" @click="edit(row)"
                >编辑</el-button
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
      <el-form-item label="角色">
        <el-select
          v-model="draft.role"
          aria-label="用户角色"
          :disabled="draft.id === session.current?.id"
        >
          <el-option v-for="role in accountRoles" :key="role" :label="role" :value="role" />
        </el-select>
      </el-form-item>
      <el-form-item label="启用账号"
        ><el-switch v-model="draft.enabled" :disabled="draft.id === session.current?.id"
      /></el-form-item>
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
