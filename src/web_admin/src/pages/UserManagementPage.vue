<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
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
const freshUser = (): PreviewUser => ({
  id: '',
  name: '',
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
function edit(user?: PreviewUser) {
  if (user?.id === previewUserId) return
  existing.value = Boolean(user)
  draft.value = user ? { ...user } : freshUser()
  error.value = ''
  editOpen.value = true
}
function save() {
  try {
    account.saveUser(draft.value, existing.value)
    editOpen.value = false
    ElMessage.success('演示用户已保存')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '保存失败。'
  }
}
</script>
<template>
  <div class="workbench-stack">
    <WorkbenchHeader title="用户管理" description="查看用户、角色与账号状态。" />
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
      description="演示账号仅在当前标签页有效，无真实权限或密码。"
    >
      <template #actions>
        <el-input
          v-model="query"
          placeholder="搜索姓名、账号或角色"
          aria-label="搜索用户"
          clearable
          class="user-search"
        />
        <el-button type="primary" @click="edit()">新增用户</el-button>
      </template>
      <el-table :data="list" size="small" aria-label="用户列表">
        <el-table-column prop="name" label="姓名" min-width="120" />
        <el-table-column prop="id" label="账号" min-width="125" />
        <el-table-column prop="role" label="角色" min-width="95" />
        <el-table-column label="状态" width="85">
          <template #default="{ row }"
            ><el-tag :type="row.enabled ? 'success' : 'info'" effect="plain">{{
              row.enabled ? '启用' : '停用'
            }}</el-tag></template
          >
        </el-table-column>
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <span v-if="row.id === previewUserId" class="app-caption">当前账号</span>
            <el-button v-else link type="primary" @click="edit(row)">编辑</el-button>
          </template>
        </el-table-column>
      </el-table>
    </WorkbenchPanel>
  </div>
  <el-dialog
    v-model="editOpen"
    append-to-body
    :title="existing ? '编辑用户' : '新增用户'"
    width="min(28rem, 94vw)"
  >
    <el-form label-position="top" @submit.prevent="save">
      <el-form-item label="账号"
        ><el-input v-model="draft.id" maxlength="32" :readonly="existing"
      /></el-form-item>
      <el-form-item label="姓名"><el-input v-model="draft.name" maxlength="32" /></el-form-item>
      <el-form-item label="邮箱（可选）"
        ><el-input v-model="draft.email" type="email" maxlength="120"
      /></el-form-item>
      <el-form-item label="角色">
        <el-select v-model="draft.role" aria-label="用户角色">
          <el-option v-for="role in accountRoles" :key="role" :label="role" :value="role" />
        </el-select>
      </el-form-item>
      <el-form-item label="启用账号"><el-switch v-model="draft.enabled" /></el-form-item>
      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
      <div class="workbench-actions user-dialog-actions">
        <el-button @click="editOpen = false">取消</el-button>
        <el-button native-type="submit" type="primary">保存</el-button>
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
