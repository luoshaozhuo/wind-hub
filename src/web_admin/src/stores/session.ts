import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { resource } from '../api/resource'
import { queryClient } from '../api/queryClient'
import type { AdminUser, ProfileInput } from '../domain/admin'

export type SessionInfo = {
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
  async function refresh(input?: unknown) {
    const next = await resource<SessionInfo>('admin/session', input)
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
    await refresh({ action: 'logout' })
    queryClient.clear()
  }
  async function signIn(password: string) {
    await refresh({ action: 'login', password })
  }
  async function changeProfile(input: ProfileInput, password: string) {
    await refresh({ action: 'profile', input, password })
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
    current: computed(() => session.value?.current),
    help: computed(() => session.value?.help),
    label: computed(() => session.value?.label),
    notice: computed(() => session.value?.notice),
    passwordRequired: computed(() => session.value?.passwordRequired),
  }
})
