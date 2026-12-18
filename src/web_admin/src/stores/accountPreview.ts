import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { useAuditPreview } from './auditPreview'

import { accountRoles, type ProfileInput, type AdminUser } from '../domain/admin'
type UserInput = Omit<AdminUser, 'id'>
type PreviewVerifier = { salt: string; digest: string }
export const previewUserId = 'mock-admin'
const demoUsers: AdminUser[] = [
  { id: previewUserId, name: '演示管理员', phone: '', email: '', role: '管理员', enabled: true },
  {
    id: 'mock-operator',
    name: '演示运维员',
    phone: '',
    email: '',
    role: '运维人员',
    enabled: true,
  },
  { id: 'mock-viewer', name: '演示观察员', phone: '', email: '', role: '只读用户', enabled: false },
]
const key = 'wind-hub:preview-account-v1'

function initialState() {
  const defaults = {
    users: demoUsers.map((user) => ({ ...user })),
    signedIn: true,
    verifiers: {} as Record<string, PreviewVerifier>,
  }
  try {
    const saved = JSON.parse(sessionStorage.getItem(key) ?? 'null')
    if (
      saved &&
      typeof saved.signedIn === 'boolean' &&
      Array.isArray(saved.users) &&
      saved.users.some(
        (user: AdminUser) => user.id === previewUserId && user.role === '管理员' && user.enabled,
      )
    ) {
      return {
        ...defaults,
        signedIn: saved.signedIn as boolean,
        users: (saved.users as AdminUser[]).map((user) => ({ ...user, phone: user.phone ?? '' })),
        verifiers: (saved.verifiers ?? {}) as Record<string, PreviewVerifier>,
      }
    }
  } catch {
    /* Local persistence is optional in the demo. */
  }
  return defaults
}
function cleanProfile(input: ProfileInput): ProfileInput {
  const name = input.name.trim(),
    phone = input.phone.trim(),
    email = input.email.trim()
  if (!name || name.length > 32) throw Error('请输入 1–32 个字符的姓名。')
  if (phone && (!/^\+?[\d ()-]{7,32}$/.test(phone) || !/^\d{7,20}$/.test(phone.replace(/\D/g, ''))))
    throw Error('联系电话格式不正确。')
  if (email && (email.length > 120 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)))
    throw Error('联系邮箱格式不正确。')
  return { name, phone, email }
}
const hex = (bytes: Uint8Array) =>
  Array.from(bytes, (x) => x.toString(16).padStart(2, '0')).join('')
async function derive(password: string, salt: string) {
  if (!globalThis.crypto?.subtle) throw Error('当前环境不能处理演示密码，请使用 HTTPS 预览。')
  const bytes = Uint8Array.from(salt.match(/../g) ?? [], (pair) => parseInt(pair, 16))
  const material = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(password),
    'PBKDF2',
    false,
    ['deriveBits'],
  )
  const digest = await crypto.subtle.deriveBits(
    { name: 'PBKDF2', salt: bytes, iterations: 600_000, hash: 'SHA-256' },
    material,
    256,
  )
  return hex(new Uint8Array(digest))
}
async function makeVerifier(password: string): Promise<PreviewVerifier | undefined> {
  if (!password) return undefined
  if (password.length < 8 || password.length > 64 || !password.trim())
    throw Error('演示密码须为 8–64 个字符，且不能全是空格。')
  const salt = hex(crypto.getRandomValues(new Uint8Array(16)))
  return { salt, digest: await derive(password, salt) }
}
export const useAccountPreview = defineStore('accountPreview', () => {
  const audit = useAuditPreview()
  const initial = initialState()
  const users = ref(initial.users)
  const signedIn = ref(initial.signedIn)
  const verifiers = ref(initial.verifiers)
  const current = computed(() =>
    signedIn.value ? users.value.find((user) => user.id === previewUserId) : undefined,
  )
  const passwordRequired = computed(() => Boolean(verifiers.value[previewUserId]))
  function save() {
    try {
      sessionStorage.setItem(
        key,
        JSON.stringify({
          users: users.value,
          signedIn: signedIn.value,
          verifiers: verifiers.value,
        }),
      )
    } catch {
      /* In-memory fallback. */
    }
  }
  function createId() {
    let id: string
    do {
      id = 'wh-' + hex(crypto.getRandomValues(new Uint8Array(6)))
    } while (users.value.some((row) => row.id === id))
    return id
  }
  async function changeProfile(input: ProfileInput, password = '') {
    if (!current.value) throw Error('当前没有可编辑的演示账号。')
    const actor = current.value.name
    const profile = cleanProfile(input)
    const verifier = await makeVerifier(password)
    if (!current.value) throw Error('演示会话已退出。')
    Object.assign(current.value, profile, { version: (current.value.version ?? 1) + 1 })
    if (verifier) verifiers.value[previewUserId] = verifier
    audit.record({
      actor,
      category: '账号',
      action: '修改个人信息',
      target: previewUserId,
      result: '成功',
    })
    if (verifier)
      audit.record({
        actor,
        category: '账号',
        action: '更改登录密码',
        target: previewUserId,
        result: '成功',
      })
    save()
  }
  async function saveUser(input: UserInput, existingId?: string, password = '') {
    if (current.value?.role !== '管理员') throw Error('用户管理仅在管理员演示会话中可用。')
    if (existingId === previewUserId && (input.role !== '管理员' || !input.enabled))
      throw Error('不能在此修改当前账号的角色或停用自身。')
    if (!accountRoles.includes(input.role)) throw Error('请选择有效角色。')
    const id = existingId ?? createId()
    const profile = cleanProfile(input)
    const initialUser = users.value.find((row) => row.id === id)
    const version = initialUser?.version ?? 1
    const verifier = await makeVerifier(password)
    if (current.value?.role !== '管理员') throw Error('演示会话已退出。')
    const index = users.value.findIndex((row) => row.id === id)
    if (existingId && index < 0) throw Error('该用户已不存在。')
    if (
      existingId &&
      (initialUser !== users.value[index] || version !== (users.value[index].version ?? 1))
    )
      throw Error('账号已变化，请刷新。')
    const next = {
      ...profile,
      role: input.role,
      enabled: input.enabled,
      id,
      version: existingId ? version + 1 : 1,
      farm_ids: initialUser?.farm_ids ?? [],
    }
    if (index >= 0) users.value.splice(index, 1, next)
    else users.value.push(next)
    if (verifier) verifiers.value[id] = verifier
    audit.record({
      actor: current.value.name,
      category: '账号',
      action: existingId ? '编辑用户' : '新增用户',
      target: id,
      result: '成功',
    })
    if (verifier)
      audit.record({
        actor: current.value.name,
        category: '账号',
        action: '设置演示密码',
        target: id,
        result: '成功',
      })
    save()
    return id
  }
  function changeAccess(
    id: string,
    change: Pick<AdminUser, 'role' | 'farm_ids'> | { enabled: false },
  ) {
    const user = users.value.find((u) => u.id === id)
    if (!user || current.value?.role !== '管理员' || id === current.value.id)
      throw Error('不允许修改此账号。')
    Object.assign(user, change, { version: (user.version ?? 1) + 1 })
    audit.record({
      actor: current.value.name,
      category: '账号',
      action: 'role' in change ? '调整角色与风场' : '停用账号',
      target: id,
      result: '成功',
    })
    save()
    return user
  }
  function changeSession(value: boolean) {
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
  function signOut() {
    changeSession(false)
  }
  async function signIn(password: string) {
    const verifier = verifiers.value[previewUserId]
    if (
      verifier &&
      (!password ||
        password.length > 64 ||
        (await derive(password, verifier.salt)) !== verifier.digest)
    ) {
      audit.record({
        actor: previewUserId,
        category: '账号',
        action: '进入演示会话',
        target: previewUserId,
        result: '失败',
      })
      throw Error('演示密码不正确。')
    }
    changeSession(true)
  }
  return {
    users,
    current,
    signedIn,
    passwordRequired,
    changeProfile,
    saveUser,
    changeAccess,
    signOut,
    signIn,
  }
})
