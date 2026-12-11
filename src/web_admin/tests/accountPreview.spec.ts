import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAccountPreview, previewUserId } from '../src/stores/accountPreview'
import { useAuditPreview } from '../src/stores/auditPreview'
import { resolveLocation } from '../src/domain/workspaces'

vi.mock('../src/api/workbench', () => ({ WORKBENCH_MOCK: true }))
beforeEach(() => {
  sessionStorage.clear()
  setActivePinia(createPinia())
})

it('has an Admin route for user management', () => {
  expect(resolveLocation('#/admin/Users').page).toBe('Users')
  expect(resolveLocation('#/analysis/Users').page).not.toBe('Users')
  expect(resolveLocation('#/admin/Audit').page).toBe('Audit')
})
it('updates the same profile shown in the roster and prevents removing its own rights', () => {
  const store = useAccountPreview()
  store.changeProfile('工程师甲', 'user@example.invalid')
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
  expect(() => store.saveUser({ ...store.current!, enabled: false }, true)).toThrow('不能在此')
  expect(() => store.changeProfile('  ', '')).toThrow('姓名')
})
it('validates unique identities and persists a preview-only sign-out in the same tab', () => {
  const store = useAccountPreview()
  const user = {
    id: 'student-demo',
    name: '演示用户',
    email: '',
    role: '只读用户' as const,
    enabled: true,
  }
  store.saveUser(user)
  expect(() => store.saveUser({ ...user, id: 'STUDENT-DEMO' })).toThrow('已存在')
  store.setSignedIn(false)
  setActivePinia(createPinia())
  const reopened = useAccountPreview()
  expect(reopened.current).toBeUndefined()
  expect(() => reopened.saveUser({ ...user, id: 'another-demo' })).toThrow('管理员演示会话')
  reopened.setSignedIn(true)
  expect(reopened.users.some((row) => row.id === user.id)).toBe(true)
})
