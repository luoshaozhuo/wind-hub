<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import { useEditGuard, confirmChange } from '../composables/useEditGuard'
import { useTableViewport } from '../composables/useTableViewport'
import TablePager from '../components/workbench/TablePager.vue'
import { computed, ref, watch } from 'vue'
import { feedback } from '../composables/feedback'

import { Plus } from '@element-plus/icons-vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { accountRoles } from '../stores/accountPreview'
import type { PreviewUser } from '../stores/accountPreview'

const request = useQuery({
  queryKey: ['admin', 'users'],
  queryFn: ({ signal }) =>
    resource<{ users: PreviewUser[]; currentId: string }>('admin/users', undefined, signal),
  retry: false,
  gcTime: 0,
})
const users = computed(() => request.data.value?.users ?? [])
const query = ref('')
const editOpen = ref(false)
const existing = ref(false)
const error = ref('')
const password = ref('')
const saving = ref(false)
const freshUser = (): PreviewUser => ({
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
function edit(user?: PreviewUser) {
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
    await resource('admin/users', {
      input,
      before: existing.value ? before : undefined,
      password: password.value,
    })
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
          <el-table-column prop="name" label="姓名" min-width="120" />
          <el-table-column prop="id" label="账号 ID" min-width="125" />
          <el-table-column prop="role" label="角色" min-width="95" />
          <el-table-column prop="phone" label="联系电话" min-width="125" />
          <el-table-column prop="email" label="联系邮箱" min-width="145" show-overflow-tooltip />
          <el-table-column label="状态" width="85">
            <template #default="{ row }"
              ><el-tag :type="row.enabled ? 'success' : 'info'" effect="plain">{{
                row.enabled ? '启用' : '停用'
              }}</el-tag></template
            >
          </el-table-column>
          <el-table-column fixed="right" label="操作" width="100">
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
    <el-form label-position="top" @submit.prevent="save">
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
          :disabled="draft.id === request.data.value?.currentId"
        >
          <el-option v-for="role in accountRoles" :key="role" :label="role" :value="role" />
        </el-select>
      </el-form-item>
      <el-form-item label="启用账号"
        ><el-switch v-model="draft.enabled" :disabled="draft.id === request.data.value?.currentId"
      /></el-form-item>
      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
      <div class="workbench-actions user-dialog-actions">
        <el-button @click="closeEdit">取消</el-button>
        <el-button native-type="submit" type="primary" :loading="saving">保存</el-button>
      </div>
    </el-form>
  </el-dialog>
</template>
<style scoped>
.user-search {
  width: min(100%, var(--app-field-width-md));
}
.user-dialog-actions {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
</style>
