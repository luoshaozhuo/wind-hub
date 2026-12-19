import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { ApiError } from '../api/client'
import { resource } from '../api/resource'
import { queryClient } from '../api/queryClient'
import type { AdminUser, ProfileInput } from '../domain/admin'

export type Preferences = {
  farm_id?: string | null
  theme?: 'light' | 'dark'
  language?: string
  layout?: number
}
export type SessionInfo = {
  preferences?: Preferences
  current: AdminUser | null
  passwordRequired: boolean
  label: string
  notice?: string
  help?: { vendor?: string; phone?: string; email?: string; license?: string; note?: string }
}
export const useSession = defineStore('session', () => {
  const session = ref<SessionInfo>()
  const loading = ref(true)
  const error = ref('')
  async function refresh() {
    const next = await resource<SessionInfo>('sessions/current').catch((e) => {
      if (e instanceof ApiError && e.status === 401)
        return { current: null, passwordRequired: true, label: '' }
      throw e
    })
    if (
      !next ||
      typeof next.passwordRequired !== 'boolean' ||
      (next.current !== null && !next.current?.id)
    )
      throw Error('会话响应无效。')
    session.value = next
  }
  async function load() {
    loading.value = true
    error.value = ''
    try {
      await refresh()
    } catch (e) {
      error.value = e instanceof Error ? e.message : '会话读取失败。'
    } finally {
      loading.value = false
    }
  }
  async function signOut() {
    session.value = await resource<SessionInfo>('sessions/current', undefined, undefined, 'DELETE')
    queryClient.clear()
  }
  async function signIn(id: string, password: string) {
    const next = await resource<SessionInfo>('sessions', { id, password })
    if (!next.current?.id) throw Error('登录响应无效。')
    queryClient.clear()
    session.value = next
  }
  async function savePreference(change: { farm_id: string | null } | { theme: 'light' | 'dark' }) {
    const owner = session.value
    if (!owner?.current) throw Error('请重新登录。')
    const farm = 'farm_id' in change
    const result = await resource<Preferences>(
      `sessions/current/${farm ? 'farm' : 'preferences'}`,
      change,
      undefined,
      farm ? 'PUT' : 'PATCH',
    )
    if (
      session.value !== owner ||
      (farm ? result.farm_id !== change.farm_id : result.theme !== change.theme)
    )
      throw Error('偏好回执不一致，请重新读取会话。')
    owner.preferences = { ...owner.preferences, ...change }
  }
  async function changeProfile(input: ProfileInput, password: string) {
    const user = session.value?.current
    if (!user) throw Error('请重新登录。')
    const patch = Object.fromEntries(
      Object.entries(input).filter(
        ([key, value]) =>
          ['name', 'phone', 'email'].includes(key) && user[key as keyof ProfileInput] !== value,
      ),
    )
    if (password) patch.password = password
    if (!Object.keys(patch).length) return
    await resource(
      `users/${encodeURIComponent(user.id)}`,
      { ...patch, version: user.version },
      undefined,
      'PATCH',
    )
    await refresh()
    await queryClient.invalidateQueries({ queryKey: ['admin', 'users'] })
  }
  return {
    refresh,
    load,
    loading,
    error,
    signIn,
    signOut,
    changeProfile,
    savePreference,
    preferredFarm: computed(() => session.value?.preferences?.farm_id),
    current: computed(() => session.value?.current),
    help: computed(() => session.value?.help),
    label: computed(() => session.value?.label),
    notice: computed(() => session.value?.notice),
    passwordRequired: computed(() => session.value?.passwordRequired),
  }
})
