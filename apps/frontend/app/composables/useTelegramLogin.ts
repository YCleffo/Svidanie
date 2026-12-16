export const telegramLoginPendingKey = 'loventra:telegram-login-until'
export const telegramLoginReturnKey = 'loventra:telegram-login-return'
const identityRequest = { retry: 0, timeout: 10000 } as const

export type TelegramLoginResult = 'pending' | 'expired' | 'authenticated' | 'error'
export type TelegramLoginOutcome = Exclude<TelegramLoginResult, 'pending'>
export type TelegramLoginHandler = (status: TelegramLoginOutcome) => Promise<void> | void

function readReturnTarget(): string | null {
  try {
    const stored = JSON.parse(localStorage.getItem(telegramLoginReturnKey) ?? 'null') as { path?: unknown, until?: unknown } | null
    if (!stored || typeof stored.path !== 'string' || !stored.path.startsWith('/') || typeof stored.until !== 'number' || stored.until <= Date.now()) return null
    return stored.path
  } catch {
    return null
  }
}

export function useTelegramLogin() {
  const link = ref('')
  const waiting = ref(false)
  const starting = ref(false)
  let timer: ReturnType<typeof setInterval> | undefined
  let polling = false
  let disposed = false

  function stopPolling() {
    if (timer) clearInterval(timer)
    timer = undefined
  }
  function rememberLogin(seconds: number) {
    try { localStorage.setItem(telegramLoginPendingKey, String(Date.now() + seconds * 1000)) } catch { /* optional storage */ }
  }
  function forgetLogin() {
    waiting.value = false
    link.value = ''
    try { localStorage.removeItem(telegramLoginPendingKey) } catch { /* optional storage */ }
    try { localStorage.removeItem(telegramLoginReturnKey) } catch { /* optional storage */ }
  }
  function hasPendingLogin() {
    try { return Number(localStorage.getItem(telegramLoginPendingKey)) > Date.now() } catch { return false }
  }
  function takeReturnPath() {
    const target = readReturnTarget()
    try { localStorage.removeItem(telegramLoginReturnKey) } catch { /* optional storage */ }
    return target
  }
  async function loadEnabled() {
    const result = await $fetch<{ telegram_enabled: boolean }>('/api/identity/status', identityRequest)
    return result.telegram_enabled === true
  }
  async function hasSession() {
    try {
      await $fetch('/api/identity/me', identityRequest)
      return true
    } catch {
      return false
    }
  }
  async function pollOnce(): Promise<TelegramLoginResult> {
    if (polling || disposed) return 'pending'
    polling = true
    try {
      const result = await $fetch<{ status: 'pending' | 'expired' | 'authenticated' }>('/api/identity/poll', { ...identityRequest, method: 'POST' })
      if (result.status === 'authenticated') {
        stopPolling()
        forgetLogin()
        return 'authenticated'
      }
      if (result.status === 'expired') {
        stopPolling()
        forgetLogin()
        return (await hasSession()) ? 'authenticated' : 'expired'
      }
      return 'pending'
    } catch {
      stopPolling()
      if (await hasSession()) {
        forgetLogin()
        return 'authenticated'
      }
      return 'error'
    } finally {
      polling = false
    }
  }
  async function check(onResult?: TelegramLoginHandler): Promise<TelegramLoginResult> {
    const result = await pollOnce()
    if (result !== 'pending') await onResult?.(result)
    return result
  }
  function startPolling(onResult?: TelegramLoginHandler) {
    if (timer || disposed) return
    timer = setInterval(() => { void check(onResult) }, 2500)
  }
  async function begin(returnPath?: string): Promise<boolean> {
    if (starting.value || polling || disposed) return false
    stopPolling()
    starting.value = true
    const popup = window.open('about:blank', '_blank')
    if (popup) popup.opener = null
    try {
      const result = await $fetch<{ url: string, expires_in?: number }>('/api/identity/challenge', { ...identityRequest, method: 'POST' })
      const url = new URL(result.url)
      if (url.origin !== 'https://t.me' || !/^\/[A-Za-z0-9_]+$/.test(url.pathname)) throw new Error('Invalid bot URL')
      const seconds = result.expires_in ?? 300
      link.value = url.href
      waiting.value = true
      rememberLogin(seconds)
      if (returnPath) {
        try { localStorage.setItem(telegramLoginReturnKey, JSON.stringify({ path: returnPath, until: Date.now() + seconds * 1000 })) } catch { /* optional storage */ }
      }
      if (disposed) { popup?.close(); return true }
      if (popup && !popup.closed) popup.location.replace(url.href)
      return true
    } catch {
      popup?.close()
      return false
    } finally {
      starting.value = false
    }
  }
  onBeforeUnmount(() => {
    disposed = true
    stopPolling()
  })
  return {
    link, waiting, starting,
    rememberLogin, forgetLogin, hasPendingLogin, takeReturnPath, loadEnabled,
    pollOnce, check, startPolling, stopPolling, begin,
  }
}
