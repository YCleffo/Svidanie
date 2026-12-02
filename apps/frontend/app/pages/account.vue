<script setup lang="ts">
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import CommunityAccount from '~/components/preview/CommunityAccount.vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import MediaLibrary from '~/components/preview/MediaLibrary.vue'
import InvitationLibrary from '~/components/preview/InvitationLibrary.vue'

interface Creator { id: string, display_name: string, username: string | null }
const telegram = useTelegram()
function reloadMiniApp() { window.location.reload() }
const creator = ref<Creator | null>(null)
const notifications = ref<boolean | null>(null)
const notificationBusy = ref(false)
async function loadNotifications() {
  notifications.value = (await $fetch<{ enabled: boolean }>('/api/identity/notifications').catch(() => null))?.enabled ?? null
}
async function toggleNotifications() {
  if (notifications.value === null || notificationBusy.value) return
  const target = !notifications.value
  notificationBusy.value = true
  try {
    const sdk = (window as Window & { Telegram?: { WebApp?: import('~/composables/useTelegram').TelegramWebApp } }).Telegram?.WebApp
    if (target && telegram.active.value && sdk?.isVersionAtLeast?.('6.9') && sdk.requestWriteAccess) {
      const grant = await new Promise<boolean>(resolve => sdk.requestWriteAccess!(resolve))
      if (!grant) return
    }
    notifications.value = (await $fetch<{ enabled: boolean }>('/api/identity/notifications', { method: 'PUT', body: { enabled: target } })).enabled
  } catch { error.value = 'Не удалось изменить настройки уведомлений.' }
  finally { notificationBusy.value = false }
}
const { branding } = useBranding()
const enabled = ref(false)
const link = ref('')
const busy = ref(true)
const error = ref('')
const deleting = ref(false)
const deleteDialog = ref(false)
const confirmation = ref('')
const deleted = ref(false)
async function deleteAccount() {
  if (deleting.value || confirmation.value !== 'DELETE') return
  deleting.value = true; error.value = ''
  try {
    await $fetch('/api/identity/account', { method: 'DELETE', body: { confirm: 'DELETE' } })
    creator.value = null; deleteDialog.value = false; confirmation.value = ''; deleted.value = true
  } catch (err) {
    const status = (err as { statusCode?: number }).statusCode
    error.value = status === 409 ? 'Сначала завершите сверку незаконченных платежей через поддержку.' : 'Не удалось удалить аккаунт. Попробуйте снова.'
  } finally { deleting.value = false }
}
let timer: ReturnType<typeof setInterval> | undefined
let polling = false
let disposed = false
function stop() { if (timer) clearInterval(timer); timer = undefined }
async function load() {
  try { creator.value = await $fetch<Creator>('/api/identity/me'); await loadNotifications() }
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
    if (telegram.active.value && telegram.status.value !== 'authenticated') {
      error.value = 'Не удалось выполнить автоматический вход. Откройте приложение заново из Telegram.'
      return
    }
    await load()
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
        <BaseNotice v-if="deleted" kind="success">Аккаунт удалён. Ссылки больше не работают.</BaseNotice>
        <p v-if="busy" role="status">Проверяем вход…</p>
        <template v-else-if="creator">
          <p>Здравствуйте, {{ creator.display_name }}!</p>
          <NuxtLink to="/constructor" class="ui-button ui-button--primary">Создать открытку</NuxtLink>
          <BaseButton variant="secondary" @click="logout">Выйти</BaseButton>
        </template>
        <template v-else-if="telegram.active.value && telegram.status.value === 'error'">
          <p>Не удалось подтвердить вход в Telegram. Закройте Mini App и откройте её заново.</p>
          <BaseButton variant="secondary" @click="reloadMiniApp">Повторить загрузку</BaseButton>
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
    <CommunityAccount v-if="creator" />
    <section v-if="creator" class="editor-panel editor-content"><h2>Поддержка</h2><p>Создавайте обращения и получайте ответы в личном кабинете.</p><NuxtLink to="/support" class="ui-button ui-button--secondary">Мои обращения</NuxtLink></section>
    <section v-if="creator" class="editor-panel editor-content">
            <h2>Уведомления Telegram</h2>
      <p>Сообщения об оплате, открытии открытки, ответе получателя и сроке действия.</p>
      <BaseButton v-if="notifications !== null" variant="secondary" :disabled="notificationBusy" @click="toggleNotifications">{{ notifications ? 'Отключить уведомления' : 'Включить уведомления' }}</BaseButton>
    </section>
    <section v-if="creator" class="editor-panel editor-content">
      <h2>Конфиденциальность</h2>
      <p>Удаление аккаунта закрывает все ссылки и удаляет личные послания, ответы, профиль и медиа. Финансовые записи без Telegram-профиля сохраняются для сверки.</p>
      <BaseButton variant="secondary" @click="confirmation = ''; deleteDialog = true">Удалить аккаунт</BaseButton>
    </section>
    <BaseDialog v-model="deleteDialog" title="Удаление аккаунта">
      <p>Это действие необратимо. Оплаченные ссылки также перестанут работать; автоматического возврата не будет.</p>
      <label class="field">Введите DELETE для подтверждения<input v-model="confirmation" class="ui-input" autocomplete="off"></label>
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseButton :disabled="deleting || confirmation !== 'DELETE'" @click="deleteAccount">Удалить навсегда</BaseButton>
      <BaseButton variant="secondary" :disabled="deleting" @click="deleteDialog = false">Отмена</BaseButton>
    </BaseDialog>
    </main>
  </div>
</template>
