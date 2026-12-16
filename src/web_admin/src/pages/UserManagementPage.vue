<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { accountRoles, previewUserId, useAccountPreview } from '../stores/accountPreview'
import type { PreviewUser } from '../stores/accountPreview'

const account = useAccountPreview()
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
  return account.users.filter((user) =>
    [user.id, user.name, user.role].some((text) => text.toLowerCase().includes(term)),
  )
})
const addRow = freshUser()
const tableRows = computed(() => [...list.value, addRow])
function mergeAddRow({ row, columnIndex }: { row: PreviewUser; columnIndex: number }) {
  if (row.id !== addRow.id) return
  return columnIndex === 0 ? [1, 7] : [0, 0]
}
function edit(user?: PreviewUser) {
  existing.value = Boolean(user)
  draft.value = user ? { ...user } : freshUser()
  password.value = ''
  error.value = ''
  editOpen.value = true
}
async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await account.saveUser(draft.value, existing.value ? draft.value.id : undefined, password.value)
    password.value = ''
    editOpen.value = false
    ElMessage.success('演示用户已保存')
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
    <el-alert
      v-if="!WORKBENCH_MOCK"
      title="正式账号服务尚未接入"
      type="info"
      :closable="false"
      show-icon
    />
    <WorkbenchPanel
      v-else
      compact
      title="用户列表"
      description="仅用于当前标签页演示，不对应真实账号、权限或凭据。"
    >
      <template #actions>
        <el-input
          v-model="query"
          placeholder="搜索姓名、账号或角色"
          aria-label="搜索用户"
          clearable
          class="user-search"
        />
      </template>
      <el-table
        :data="tableRows"
        row-key="id"
        :span-method="mergeAddRow"
        size="small"
        aria-label="用户列表"
      >
        <el-table-column prop="name" label="姓名" min-width="120">
          <template #default="{ row }">
            <el-button v-if="row.id === addRow.id" :icon="Plus" text type="primary" @click="edit()">
              新增用户
            </el-button>
            <template v-else>{{ row.name }}</template>
          </template>
        </el-table-column>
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
            <el-button link type="primary" @click="edit(row)">编辑</el-button>
          </template>
        </el-table-column>
      </el-table>
      <p v-if="!list.length" class="app-caption">没有符合条件的用户。</p>
    </WorkbenchPanel>
  </div>
  <el-dialog
    v-model="editOpen"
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
          placeholder="仅填写演示密码，留空不修改"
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
          :disabled="draft.id === previewUserId"
        >
          <el-option v-for="role in accountRoles" :key="role" :label="role" :value="role" />
        </el-select>
      </el-form-item>
      <el-form-item label="启用账号"
        ><el-switch v-model="draft.enabled" :disabled="draft.id === previewUserId"
      /></el-form-item>
      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
      <div class="workbench-actions user-dialog-actions">
        <el-button @click="editOpen = false">取消</el-button>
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
