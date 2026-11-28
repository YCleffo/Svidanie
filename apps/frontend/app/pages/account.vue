<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import MediaLibrary from '~/components/preview/MediaLibrary.vue'
import InvitationLibrary from '~/components/preview/InvitationLibrary.vue'

interface Creator { id: string, display_name: string, username: string | null }
interface TelegramWebApp { initData: string, ready: () => void }
const creator = ref<Creator | null>(null)
const { branding } = useBranding()
const enabled = ref(false)
const link = ref('')
const busy = ref(true)
const error = ref('')
let timer: ReturnType<typeof setInterval> | undefined
let polling = false
let disposed = false
function stop() { if (timer) clearInterval(timer); timer = undefined }
async function load() {
  try { creator.value = await $fetch<Creator>('/api/identity/me') }
  catch { creator.value = null }
}
async function poll() {
  if (polling || disposed) return
  polling = true
  try {
    const result = await $fetch<{ status: 'pending' | 'expired' | 'authenticated' }>('/api/identity/poll', { method: 'POST' })
    if (result.status !== 'pending') {
      stop(); link.value = ''
      if (result.status === 'authenticated') await load()
      else error.value = 'Запрос истёк. Начните вход заново.'
    }
  } catch { stop(); link.value = ''; error.value = 'Не удалось проверить вход.' }
  finally { polling = false }
}
async function begin() {
  stop(); error.value = ''; busy.value = true
  try {
    const result = await $fetch<{ url: string }>('/api/identity/challenge', { method: 'POST' })
    link.value = result.url
    if (!disposed) timer = setInterval(poll, 2500)
  } catch { error.value = 'Не удалось начать вход.' }
  finally { busy.value = false }
}
async function logout() {
  try { await $fetch('/api/identity/logout', { method: 'POST' }); creator.value = null }
  catch { error.value = 'Не удалось выйти.' }
}
onMounted(async () => {
  try {
    enabled.value = (await $fetch<{ telegram_enabled: boolean }>('/api/identity/status')).telegram_enabled
    await load()
    if (enabled.value && !creator.value && window.location.hash.includes('tgWebAppData=')) {
      const script = document.createElement('script')
      script.src = 'https://telegram.org/js/telegram-web-app.js'
      await new Promise<void>((resolve, reject) => { script.onload = () => resolve(); script.onerror = () => reject(new Error('Telegram SDK unavailable')); document.head.append(script) })
      const webapp = (window as Window & { Telegram?: { WebApp?: TelegramWebApp } }).Telegram?.WebApp
      if (webapp?.initData) {
        webapp.ready()
        await $fetch('/api/identity/miniapp', { method: 'POST', body: { init_data: webapp.initData } })
        await load()
      }
    }
  } catch { error.value = 'Не удалось выполнить автоматический вход.' }
  finally { busy.value = false }
})
onBeforeUnmount(() => { disposed = true; stop() })
useHead({ title: 'Личный кабинет', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
</script>

<template>
  <div>
    <SiteHeader />
    <main class="site-shell auth-shell">
      <section class="editor-panel editor-content">
        <h1 class="auth-title">Личный кабинет</h1>
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <p v-if="busy" role="status">Проверяем вход…</p>
        <template v-else-if="creator">
          <p>Здравствуйте, {{ creator.display_name }}!</p>
          <NuxtLink to="/constructor" class="ui-button ui-button--primary">Создать открытку</NuxtLink>
          <BaseButton variant="secondary" @click="logout">Выйти</BaseButton>
        </template>
        <template v-else-if="enabled">
          <p>Войдите через Telegram. Подтвердите запрос в боте и вернитесь в этот браузер.</p>
          <a v-if="link" :href="link" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--primary">Открыть бота</a>
          <p v-if="link" role="status">Ожидаем подтверждения…</p>
          <BaseButton :variant="link ? 'secondary' : 'primary'" @click="begin">{{ link ? 'Новый запрос' : 'Войти через Telegram' }}</BaseButton>
        </template>
        <BaseNotice v-else kind="info">Telegram-вход пока не настроен. Конструктор доступен без регистрации.</BaseNotice>
        <NuxtLink to="/constructor" class="back-link">К конструктору</NuxtLink>
      </section>
    <InvitationLibrary v-if="creator" />
    <MediaLibrary v-if="creator && branding.mediaEnabled" />
    </main>
  </div>
</template>
