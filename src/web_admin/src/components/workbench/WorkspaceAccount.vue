<script setup lang="ts">
import { computed, ref } from 'vue'
import { QuestionFilled, SwitchButton, User } from '@element-plus/icons-vue'
import { feedback } from '../../composables/feedback'
import { useEditGuard } from '../../composables/useEditGuard'
import { useSession } from '../../stores/session'

const emit = defineEmits<{ logout: [] }>()
const account = useSession()
const name = computed(() => account.current?.name ?? '账号未接入')
const role = computed(() => account.current?.role ?? '未配置')
const initial = computed(() =>
  account.current ? Array.from(name.value).slice(0, 2).join('') : '—',
)
const profileOpen = ref(false)
const helpOpen = ref(false)
const displayName = ref('')
const phone = ref('')
const email = ref('')
const password = ref('')
const saving = ref(false)
const error = ref('')
const details = computed(() => [
  ['出品方', account.help?.vendor || '未配置'],
  ['联系电话', account.help?.phone || '未配置'],
  ['联系邮箱', account.help?.email || '未配置'],
  ['当前软件授权 ID', account.help?.license || '未配置'],
])

async function command(value: string) {
  if (value === 'help') helpOpen.value = true
  if (value === 'profile' && account.current) {
    displayName.value = account.current.name
    phone.value = account.current.phone
    email.value = account.current.email
    password.value = ''
    error.value = ''
    profileOpen.value = true
  }
  if (value === 'logout' && account.current) emit('logout')
}
const mayClose = useEditGuard(
  '个人信息',
  () =>
    profileOpen.value &&
    (displayName.value !== account.current?.name ||
      phone.value !== account.current?.phone ||
      email.value !== account.current?.email ||
      !!password.value),
)
async function closeProfile() {
  if (!saving.value && (await mayClose())) {
    profileOpen.value = false
    password.value = ''
  }
}
async function save() {
  if (saving.value) return
  saving.value = true
  try {
    await account.changeProfile(
      { name: displayName.value, phone: phone.value, email: email.value },
      password.value,
    )
    password.value = ''
    profileOpen.value = false
    feedback.success('个人信息已保存')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '保存失败。'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="workspace-account">
    <el-dropdown
      placement="top-start"
      trigger="click"
      @command="command"
      class="workspace-account-dropdown"
    >
      <button type="button" class="workspace-account-trigger" aria-label="用户菜单">
        <el-avatar :size="32" class="workspace-account-avatar">{{ initial }}</el-avatar>
        <span class="workspace-account-labels">
          <strong :title="name">{{ name }}</strong>
          <span>{{ role }}</span>
        </span>
      </button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="profile" :icon="User" :disabled="!account.current"
            >修改个人信息</el-dropdown-item
          >
          <el-dropdown-item command="help" :icon="QuestionFilled">获取帮助</el-dropdown-item>
          <el-dropdown-item
            command="logout"
            :icon="SwitchButton"
            :disabled="!account.current"
            divided
            >退出登录</el-dropdown-item
          >
        </el-dropdown-menu>
      </template>
    </el-dropdown>
    <el-dialog
      v-model="profileOpen"
      :before-close="closeProfile"
      append-to-body
      title="修改个人信息"
      width="min(28rem, 94vw)"
    >
      <el-form id="admin-profile-form" label-position="top" @submit.prevent="save">
        <el-form-item label="账号 ID"
          ><el-input :model-value="account.current?.id" readonly
        /></el-form-item>
        <el-form-item label="角色"><el-input :model-value="role" readonly /></el-form-item>
        <el-form-item label="姓名"><el-input v-model="displayName" maxlength="32" /></el-form-item>
        <el-form-item label="登录密码"
          ><el-input
            v-model="password"
            type="password"
            autocomplete="new-password"
            maxlength="64"
            placeholder="留空不修改，请勿复用其他系统的密码"
        /></el-form-item>
        <el-form-item label="联系电话"
          ><el-input v-model="phone" type="tel" maxlength="32"
        /></el-form-item>
        <el-form-item label="联系邮箱"
          ><el-input v-model="email" maxlength="120" type="email"
        /></el-form-item> </el-form
      ><template #footer>
        <p v-if="error" role="alert" class="profile-error">{{ error }}</p>
        <div class="workbench-actions workspace-account-actions">
          <el-button @click="closeProfile">取消</el-button>
          <el-button form="admin-profile-form" native-type="submit" type="primary" :loading="saving"
            >保存</el-button
          >
        </div>
      </template>
    </el-dialog>
    <el-dialog v-model="helpOpen" append-to-body title="获取帮助" width="min(28rem, 94vw)">
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item v-for="[label, value] in details" :key="label" :label="label">{{
          value
        }}</el-descriptions-item>
      </el-descriptions>
      <p v-if="account.help?.note" class="app-caption">{{ account.help.note }}</p>
    </el-dialog>
  </div>
</template>

<style scoped>
.profile-error {
  color: var(--el-color-danger);
  margin: 0;
  text-align: start;
  overflow-wrap: anywhere;
  max-height: 15dvh;
  overflow: auto;
}
.workspace-account {
  flex: none;
  border-top: var(--app-line-thin) var(--app-border);
  padding: var(--app-space-2);
  background: var(--app-bg-surface);
}
.workspace-account-dropdown {
  width: 100%;
}
.workspace-account-trigger {
  width: 100%;
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
  padding: var(--app-space-2);
  border: 0;
  border-radius: var(--app-control-radius);
  background: transparent;
  color: var(--app-text-primary);
  text-align: left;
  cursor: pointer;
  font: inherit;
}
.workspace-account-trigger:hover {
  background: var(--app-bg-subtle);
}
.workspace-account-trigger:focus-visible {
  outline: var(--app-line-strong) var(--el-color-primary);
  outline-offset: -2px;
}
.workspace-account-avatar {
  flex: none;
  color: var(--el-color-primary-dark-2);
  background: var(--el-color-primary-light-9);
  font-size: var(--app-font-caption);
}
.workspace-account-labels {
  display: grid;
  flex: 1;
  min-width: 0;
  gap: var(--app-space-1);
}
.workspace-account-labels strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--app-font-label);
}
.workspace-account-labels span {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.workspace-account-actions {
  justify-content: flex-end;
  margin-top: var(--app-space-3);
}
</style>
