import { webcrypto } from 'node:crypto'
import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAccountPreview, previewUserId } from '../src/stores/accountPreview'
import { useAuditPreview } from '../src/stores/auditPreview'
import { resolveLocation } from '../src/domain/workspaces'

vi.mock('../src/api/workbench', () => ({ WORKBENCH_MOCK: true }))
beforeEach(() => {
  vi.stubGlobal('crypto', webcrypto)
  sessionStorage.clear()
  setActivePinia(createPinia())
})

it('has an Admin route for user management', () => {
  expect(resolveLocation('#/admin/Users').page).toBe('Users')
  expect(resolveLocation('#/analysis/Users').page).not.toBe('Users')
  expect(resolveLocation('#/admin/Audit').page).toBe('Audit')
})
it('updates the same profile shown in the roster and prevents removing its own rights', async () => {
  const store = useAccountPreview()
  await store.changeProfile({
    name: '工程师甲',
    phone: '+86 138-0000-0000',
    email: 'user@example.invalid',
  })
  expect(store.current?.name).toBe('工程师甲')
  const event = useAuditPreview().events[0]
  expect(event).toMatchObject({
    action: '修改个人信息',
    actor: '演示管理员',
    result: '成功',
    source: '本次预览',
  })
  expect(JSON.stringify(event)).not.toContain('user@example.invalid')
  expect(store.users.find((user) => user.id === previewUserId)?.email).toBe('user@example.invalid')
  await expect(
    store.saveUser({ ...store.current!, enabled: false }, previewUserId),
  ).rejects.toThrow('不能在此')
  await expect(store.changeProfile({ name: ' ', phone: '', email: '' })).rejects.toThrow('姓名')
})
it('validates unique identities and persists a preview-only sign-out in the same tab', async () => {
  const store = useAccountPreview()
  const user = {
    phone: '',
    name: '演示用户',
    email: '',
    role: '只读用户' as const,
    enabled: true,
  }
  const id = await store.saveUser(user)
  const secondId = await store.saveUser(user)
  expect(id).toMatch(/^wh-[a-f0-9]{12}$/)
  expect(secondId).not.toBe(id)
  await store.saveUser({ ...user, name: '已编辑' }, id)
  expect(store.users.find((row) => row.id === id)?.name).toBe('已编辑')
  await store.changeProfile({ name: '演示管理员', phone: '', email: '' }, 'OnlyDemo-29')
  expect(JSON.stringify(sessionStorage)).not.toContain('OnlyDemo-29')
  store.signOut()
  setActivePinia(createPinia())
  const reopened = useAccountPreview()
  expect(reopened.current).toBeUndefined()
  await expect(reopened.saveUser(user)).rejects.toThrow('管理员演示会话')
  await expect(reopened.signIn('wrong-password')).rejects.toThrow('不正确')
  await reopened.signIn('OnlyDemo-29')
  expect(reopened.users.some((row) => row.id === id)).toBe(true)
})
