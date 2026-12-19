import { clearCreatorRecovery } from '#shared/utils/draft-storage'

export interface CreatorProfile {
  id: string
  display_name: string
  username: string | null
  telegram_linked: boolean
}

export function useCreatorSession() {
  const creator = useState<CreatorProfile | null>('creator-profile', () => null)
  const revision = useState('creator-profile-revision', () => 0)
  const loggingOut = useState('creator-logging-out', () => false)
  const logoutError = useState('creator-logout-error', () => '')
  const telegram = useTelegram()
  const login = useTelegramLogin()

  async function load(timeout = 10000) {
    const request = ++revision.value
    try {
      const profile = await $fetch<CreatorProfile>('/api/identity/me', { retry: 0, timeout })
      if (request === revision.value && !loggingOut.value) creator.value = profile
      return profile
    } catch (error) {
      if (request === revision.value) creator.value = null
      throw error
    }
  }

  function invalidate() {
    revision.value++
    creator.value = null
  }

  function clear() {
    if (creator.value) clearCreatorRecovery(creator.value.id)
    invalidate()
  }

  async function logout() {
    if (loggingOut.value) return
    loggingOut.value = true
    logoutError.value = ''
    try {
      await $fetch('/api/identity/logout', { retry: 0, timeout: 10000, method: 'POST' })
      clear()
      login.forgetLogin()
      if (telegram.active.value) telegram.status.value = 'error'
    } catch (error) {
      logoutError.value = 'Не удалось выйти из аккаунта. Попробуйте ещё раз.'
      throw error
    } finally { loggingOut.value = false }
  }

  return { creator, load, clear, invalidate, logout, loggingOut, logoutError }
}
