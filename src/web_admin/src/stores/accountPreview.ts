import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { useAuditPreview } from './auditPreview'
import { WORKBENCH_MOCK } from '../api/workbench'

export const accountRoles = ['管理员', '运维人员', '只读用户'] as const
export type AccountRole = (typeof accountRoles)[number]
export type PreviewUser = {
  id: string
  name: string
  email: string
  role: AccountRole
  enabled: boolean
}
export const previewUserId = 'mock-admin'
const demoUsers: PreviewUser[] = [
  { id: previewUserId, name: '演示管理员', email: '', role: '管理员', enabled: true },
  { id: 'mock-operator', name: '演示运维员', email: '', role: '运维人员', enabled: true },
  { id: 'mock-viewer', name: '演示观察员', email: '', role: '只读用户', enabled: false },
]
const key = 'wind-hub:preview-account-v1'
function initialState() {
  const defaults = { users: demoUsers.map((user) => ({ ...user })), signedIn: true }
  if (!WORKBENCH_MOCK) return { users: [], signedIn: false }
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) ?? 'null')
    if (
      saved &&
      typeof saved.signedIn === 'boolean' &&
      Array.isArray(saved.users) &&
      saved.users.some(
        (user: PreviewUser) => user.id === previewUserId && user.role === '管理员' && user.enabled,
      )
    )
      return saved as typeof defaults
  } catch {
    /* The demo can also run without tab storage. */
  }
  return defaults
}
function cleanProfile(name: string, email: string) {
  name = name.trim()
  email = email.trim()
  if (!name || name.length > 32) throw Error('请输入 1–32 个字符的姓名。')
  if (email && (email.length > 120 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)))
    throw Error('联系邮箱格式不正确。')
  return { name, email }
}
export const useAccountPreview = defineStore('accountPreview', () => {
  const audit = useAuditPreview()
  const initial = initialState()
  const users = ref(initial.users)
  const signedIn = ref(initial.signedIn)
  const current = computed(() =>
    signedIn.value ? users.value.find((user) => user.id === previewUserId) : undefined,
  )
  function save() {
    try {
      sessionStorage.setItem(key, JSON.stringify({ users: users.value, signedIn: signedIn.value }))
    } catch {
      /* In-memory fallback. */
    }
  }
  function changeProfile(name: string, email: string) {
    if (!WORKBENCH_MOCK || !current.value) throw Error('当前没有可编辑的演示账号。')
    const actor = current.value.name
    Object.assign(current.value, cleanProfile(name, email))
    audit.record({
      actor,
      category: '账号',
      action: '修改个人信息',
      target: previewUserId,
      result: '成功',
    })
    save()
  }
  function saveUser(user: PreviewUser, existing = false) {
    if (!WORKBENCH_MOCK || current.value?.role !== '管理员')
      throw Error('用户管理仅在管理员演示会话中可用。')
    const id = user.id.trim()
    if (!/^[a-z][a-z0-9_.-]{2,31}$/i.test(id))
      throw Error('账号需以字母开头，并使用 3–32 个字母、数字或 . _ -。')
    if (id.toLowerCase() === previewUserId)
      throw Error('当前用户请通过「修改个人信息」编辑，不能在此修改角色或停用。')
    if (!accountRoles.includes(user.role)) throw Error('请选择有效角色。')
    const index = users.value.findIndex((row) => row.id.toLowerCase() === id.toLowerCase())
    if (existing ? index < 0 : index >= 0)
      throw Error(existing ? '该用户已不存在。' : '该账号已存在。')
    const next = { ...user, ...cleanProfile(user.name, user.email), id }
    if (existing) users.value.splice(index, 1, next)
    else users.value.push(next)
    audit.record({
      actor: current.value.name,
      category: '账号',
      action: existing ? '编辑用户' : '新增用户',
      target: id,
      result: '成功',
    })
    save()
  }
  function setSignedIn(value: boolean) {
    if (!WORKBENCH_MOCK) return
    if (signedIn.value === value) return
    const actor = users.value.find((user) => user.id === previewUserId)?.name ?? '演示管理员'
    signedIn.value = value
    audit.record({
      actor,
      category: '账号',
      action: value ? '进入演示会话' : '退出演示会话',
      target: previewUserId,
      result: '成功',
    })
    save()
  }
  return { users, current, signedIn, changeProfile, saveUser, setSignedIn }
})
