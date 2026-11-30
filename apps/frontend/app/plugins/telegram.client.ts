import type { TelegramWebApp } from '~/composables/useTelegram'
import { telegramLaunchPath } from '#shared/utils/telegram-launch'

type TelegramWindow = Window & { Telegram?: { WebApp?: TelegramWebApp } }

function getWebApp() { return (window as TelegramWindow).Telegram?.WebApp }

function loadSdk(): Promise<TelegramWebApp | undefined> {
  if (getWebApp()?.initData) return Promise.resolve(getWebApp())
  const launch = new URLSearchParams(location.hash.slice(1))
  let saved = false
  try { saved = !!sessionStorage.getItem('loventra:telegram-launch') } catch { /* WebView storage unavailable */ }
  if (!launch.has('tgWebAppData') && !saved) return Promise.resolve(undefined)
  return new Promise(resolve => {
    const script = document.createElement('script')
    script.src = 'https://telegram.org/js/telegram-web-app.js'
    const timer = window.setTimeout(() => resolve(undefined), 8000)
    script.onload = () => { clearTimeout(timer); resolve(getWebApp()) }
    script.onerror = () => { clearTimeout(timer); script.remove(); resolve(undefined) }
    document.head.append(script)
  })
}

export default defineNuxtPlugin(async (nuxtApp) => {
  const { active, status } = useTelegram()
  const router = useRouter()
  const webapp = await loadSdk()
  if (!webapp?.initData) return
  active.value = true
  status.value = 'loading'
  try { sessionStorage.setItem('loventra:telegram-launch', '1') } catch { /* optional storage */ }
  const root = document.documentElement
  root.dataset.telegram = 'true'
  const supported = (version: string) => webapp.isVersionAtLeast?.(version) === true
  function syncViewport() {
    const app = webapp!
    if (app.viewportHeight && Number.isFinite(app.viewportHeight)) root.style.setProperty('--loventra-tg-height', app.viewportHeight + 'px')
    for (const side of ['top', 'right', 'bottom', 'left'] as const) {
      const value = Math.max(0, app.safeAreaInset?.[side] ?? 0) + Math.max(0, app.contentSafeAreaInset?.[side] ?? 0)
      root.style.setProperty('--loventra-tg-' + side, value + 'px')
    }
  }
  const initialPosition = Number(history.state?.position ?? 0)
  function syncBack() {
    if (!supported('6.1')) return
    if (router.currentRoute.value.path === '/') webapp?.BackButton?.hide()
    else webapp?.BackButton?.show()
  }
  function goBack() {
    if (Number(history.state?.position ?? 0) > initialPosition) router.back()
    else void router.push('/')
  }
  const removeRouteHook = router.afterEach(syncBack)
  const events = ['viewportChanged', ...(supported('8.0') ? ['safeAreaChanged', 'contentSafeAreaChanged', 'fullscreenChanged'] : [])]
  for (const event of events) webapp.onEvent?.(event, syncViewport)
  if (supported('6.1')) webapp.BackButton?.onClick(goBack)
  syncViewport()
  syncBack()
  nuxtApp.hook('app:mounted', () => {
    webapp.ready()
    webapp.expand?.()
    if (supported('8.0') && ['android', 'ios'].includes(webapp.platform ?? '')) {
      try { webapp.requestFullscreen?.() } catch { /* expanded mode remains usable */ }
    }
    const start = webapp.initDataUnsafe?.start_param ?? ''
    const destination = telegramLaunchPath(start)
    if (destination && router.currentRoute.value.path === '/') void router.replace(destination)
  })
  if (import.meta.hot) import.meta.hot.dispose(() => {
    removeRouteHook()
    for (const event of events) webapp.offEvent?.(event, syncViewport)
    webapp.BackButton?.offClick(goBack)
  })
  try {
    await $fetch('/api/identity/miniapp', { method: 'POST', body: { init_data: webapp.initData } })
    status.value = 'authenticated'
  } catch {
    status.value = 'error'
  }
})
