<script setup lang="ts">
import type { TelegramLoginOutcome } from '~/composables/useTelegramLogin'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseLoader from '~/components/ui/BaseLoader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import CommunityAccount from '~/components/preview/CommunityAccount.vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import MediaLibrary from '~/components/preview/MediaLibrary.vue'
import InvitationLibrary from '~/components/preview/InvitationLibrary.vue'
import PersonalPresets from '~/components/preview/PersonalPresets.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'

const telegram = useTelegram()
function reloadMiniApp() { window.location.reload() }
const session = useCreatorSession()
const { creator, loggingOut, logoutError } = session
const notifications = ref<boolean | null>(null)
const notificationBusy = ref(false)
const identityRequest = { retry: 0, timeout: 10000 } as const
const identityUnavailable = ref(false)
function statusOf(caught: unknown) {
  const err = caught as { statusCode?: number, status?: number, response?: { status?: number } } | null
  return err?.statusCode ?? err?.status ?? err?.response?.status ?? 0
}
async function loadNotifications() {
  notifications.value = (await $fetch<{ enabled: boolean }>('/api/identity/notifications', identityRequest).catch(() => null))?.enabled ?? null
}
async function toggleNotifications() {
  if (notifications.value === null || notificationBusy.value) return
  const target = !notifications.value
  notificationBusy.value = true
  try {
    const sdk = (window as Window & { Telegram?: { WebApp?: import('~/composables/useTelegram').TelegramWebApp } }).Telegram?.WebApp
    if (target && telegram.active.value && sdk?.isVersionAtLeast?.('6.9') && sdk.requestWriteAccess) {
      const grant = await new Promise<boolean>(resolve => {
        const timer = setTimeout(() => resolve(false), 30000)
        try { sdk.requestWriteAccess!(allowed => { clearTimeout(timer); resolve(allowed) }) }
        catch { clearTimeout(timer); resolve(false) }
      })
      if (!grant || disposed) { error.value = 'Telegram не подтвердил разрешение на уведомления. Попробуйте снова.'; return }
    }
    notifications.value = (await $fetch<{ enabled: boolean }>('/api/identity/notifications', { ...identityRequest, method: 'PUT', body: { enabled: target } })).enabled
  } catch { error.value = 'Не удалось изменить настройки уведомлений.' }
  finally { notificationBusy.value = false }
}
const { branding } = useBranding()
const enabled = ref(false)
const login = useTelegramLogin()
const { link, waiting } = login
const route = useRoute()
const router = useRouter()
const accountOptions = [{ value: 'cards', label: 'Открытки' }, { value: 'purchases', label: 'Покупки' }, { value: 'templates', label: 'Шаблоны' }] as const
type AccountView = typeof accountOptions[number]['value']
const accountView = computed<AccountView>({
  get: () => route.query.section === 'purchases' || route.query.section === 'templates' ? route.query.section : 'cards',
  set: section => { void router.replace({ query: { ...route.query, section: section === 'cards' ? undefined : section } }) },
})
const paidOrderId = ref<string | null>(null)
const paidNotice = ref('')
const refreshRequest = { retry: 0, timeout: 15000 } as const
async function followPaidOrder() {
  const candidate = route.query.paid_order
  if (typeof candidate !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(candidate)) return
  paidOrderId.value = candidate
  for (let attempt = 0; attempt < 10 && !disposed; attempt++) {
    try {
      const order = await $fetch<{ status: string }>('/api/payments/orders/' + candidate + '/refresh', { method: 'POST', ...refreshRequest })
      if (order.status === 'succeeded') {
        paidNotice.value = 'Оплата получена: открытка опубликована. Скопируйте ссылку на карточке ниже.'
        router.replace({ query: { ...route.query, paid_order: undefined } })
        return
      }
      if (order.status === 'canceled' || order.status === 'review') {
        paidNotice.value = 'Платёж не завершён. Статус заказа — на карточке ниже.'
        router.replace({ query: { ...route.query, paid_order: undefined } })
        return
      }
    } catch {
      return
    }
    await new Promise(resolve => setTimeout(resolve, 1500))
  }
}
const reviewMode = computed(() => route.query.review === '1' && !telegram.active.value)
const reviewLogin = ref('')
const reviewPassword = ref('')
const reviewBusy = ref(false)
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
    session.clear()
    deleteDialog.value = false; confirmation.value = ''; deleted.value = true
  } catch (err) {
    const status = (err as { statusCode?: number }).statusCode
    error.value = status === 409 ? 'Сначала завершите сверку незаконченных платежей через поддержку.' : 'Не удалось удалить аккаунт. Попробуйте снова.'
  } finally { deleting.value = false }
}
let disposed = false
async function load() {
  try {
    await session.load()
    identityUnavailable.value = false
    if (creator.value && creator.value.telegram_linked !== false) await loadNotifications()
  } catch (caught) {
    if (telegram.active.value) telegram.status.value = 'error'
    else if (statusOf(caught) !== 401) {
      identityUnavailable.value = true
      error.value = 'Не удалось проверить вход. Обновите страницу.'
    }
  }
}
async function signInForReview() {
  if (reviewBusy.value || !reviewMode.value || !reviewLogin.value.trim() || !reviewPassword.value) return
  login.stopPolling()
  reviewBusy.value = true
  error.value = ''
  try {
    await $fetch('/api/identity/review-login', {
      ...identityRequest,
      method: 'POST',
      body: { login: reviewLogin.value.trim(), password: reviewPassword.value },
    })
    await load()
    if (creator.value) login.forgetLogin()
    else if (!error.value) error.value = 'Не удалось подтвердить вход. Попробуйте ещё раз.'
  } catch (caught) {
    const status = statusOf(caught)
    error.value = status === 401
      ? 'Неверный логин или пароль либо срок доступа истёк.'
      : status === 429 ? 'Слишком много попыток. Попробуйте позже.' : 'Не удалось войти. Попробуйте ещё раз.'
  } finally {
    reviewPassword.value = ''
    reviewBusy.value = false
  }
}
async function onLoginOutcome(status: TelegramLoginOutcome) {
  await load()
  if (creator.value) {
    login.forgetLogin()
    error.value = ''
  } else if (status === 'expired') {
    error.value = 'Запрос истёк или открыт другой браузер. Вернитесь в исходный браузер или начните вход заново.'
  } else if (status === 'authenticated') {
    error.value = 'Не удалось проверить вход. Повторите проверку.'
  } else {
    error.value = 'Не удалось проверить вход. Вернитесь из Telegram и повторите проверку.'
  }
}
async function poll() {
  if (disposed) return
  await login.check(onLoginOutcome)
}
async function begin() {
  if (busy.value || disposed) return
  error.value = ''
  busy.value = true
  try {
    if (await login.begin('/account?telegram=return')) login.startPolling(onLoginOutcome)
    else error.value = 'Не удалось начать вход.'
  } finally {
    busy.value = false
  }
}
async function logout() {
  try {
    await session.logout()
    login.stopPolling()
    login.forgetLogin()
  } catch { /* The shared session displays the logout error. */ }
}
onMounted(async () => {
  try {
    if (!reviewMode.value) enabled.value = await login.loadEnabled()
    if (telegram.active.value && telegram.status.value !== 'authenticated') {
      session.invalidate()
      error.value = 'Не удалось выполнить автоматический вход. Откройте приложение заново из Telegram.'
      return
    }
    await load()
    if (creator.value) login.forgetLogin()
    else if (!telegram.active.value && enabled.value && !identityUnavailable.value && (login.hasPendingLogin() || route.query.telegram === 'return')) {
      waiting.value = true
      await poll()
      if (waiting.value && !disposed && !error.value) login.startPolling(onLoginOutcome)
    }
    if (creator.value) void followPaidOrder()
  } catch {
    error.value = 'Не удалось выполнить автоматический вход.'
    if (telegram.active.value) telegram.status.value = 'error'
    else identityUnavailable.value = true
  } finally { busy.value = false }
})
onBeforeUnmount(() => { disposed = true })
useHead({ title: 'Личный кабинет', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
</script>

<template>
  <div>
    <SiteHeader />
    <main class="site-shell auth-shell">
      <section class="editor-panel editor-content">
        <h1 class="auth-title">Личный кабинет</h1>
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseNotice v-if="logoutError" kind="error">{{ logoutError }}</BaseNotice>
        <BaseNotice v-if="deleted" kind="success">Аккаунт удалён. Ссылки больше не работают.</BaseNotice>
        <BaseLoader v-if="busy" icon-only />
        <template v-else-if="creator">
          <p>Здравствуйте, {{ creator.display_name }}!</p>
          <NuxtLink to="/constructor" class="ui-button ui-button--primary">Создать открытку</NuxtLink>
          <BaseButton variant="secondary" :loading="loggingOut" @click="logout">Выйти из аккаунта</BaseButton>
        </template>
        <form v-else-if="reviewMode" class="editor-content" @submit.prevent="signInForReview">
          <label class="field">
            <span class="field-label">Логин</span>
            <input v-model="reviewLogin" class="ui-input" autocomplete="username" autocapitalize="none" spellcheck="false" placeholder="Введите логин" maxlength="64" required :disabled="reviewBusy">
          </label>
          <BasePasswordField v-model="reviewPassword" label="Пароль" autocomplete="current-password" maxlength="128" required :disabled="reviewBusy" />
          <BaseButton type="submit" :loading="reviewBusy">Войти</BaseButton>
          <a href="/account" class="back-link">Вход через Telegram</a>
        </form>
        <template v-else-if="telegram.active.value && telegram.status.value === 'error'">
          <p>Не удалось подтвердить вход в Telegram. Закройте Mini App и откройте её заново.</p>
          <BaseButton variant="secondary" @click="reloadMiniApp">Повторить загрузку</BaseButton>
        </template>
        <template v-else-if="identityUnavailable && !waiting">
          <BaseButton variant="secondary" @click="reloadMiniApp">Повторить проверку входа</BaseButton>
        </template>
        <template v-else-if="enabled && !telegram.active.value">
          <p>Войдите через Telegram. Нажмите Start, подтвердите вход в боте и вернитесь на сайт.</p>
          <a v-if="link" :href="link" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--primary">Открыть бота</a>
          <p v-if="waiting" role="status">Ожидаем подтверждения в Telegram…</p>
          <BaseButton v-if="waiting" variant="secondary" @click="poll">Проверить вход</BaseButton>
          <BaseButton :variant="waiting ? 'secondary' : 'primary'" @click="begin">{{ waiting ? 'Новый запрос' : 'Войти через Telegram' }}</BaseButton>
        </template>
        <BaseNotice v-else kind="info">Telegram-вход пока не настроен. Конструктор доступен без регистрации.</BaseNotice>
        <NuxtLink v-if="!creator" to="/constructor" class="ui-button ui-button--secondary account-constructor-link">К конструктору</NuxtLink>
      </section>
    <BaseSegmented v-if="creator" v-model="accountView" :options="[...accountOptions]" label="Раздел личного кабинета" block />
    <BaseNotice v-if="paidNotice" kind="info">{{ paidNotice }}</BaseNotice>
    <InvitationLibrary v-if="creator" v-show="accountView !== 'templates'" :view="accountView === 'purchases' ? 'purchases' : 'cards'" :telegram-linked="creator.telegram_linked !== false" :highlight-order="paidOrderId" />
    <section v-if="creator && accountView === 'templates'" class="editor-panel editor-content">
      <h2>Мои шаблоны</h2>
      <PersonalPresets />
    </section>
    <MediaLibrary v-if="creator && branding.mediaEnabled" v-show="accountView === 'cards'" />
    <CommunityAccount v-if="creator" v-show="accountView === 'cards'" />
    <section v-if="creator" v-show="accountView === 'cards'" class="editor-panel editor-content"><h2>Поддержка</h2><p>Создавайте обращения и получайте ответы в личном кабинете.</p><NuxtLink to="/support" class="ui-button ui-button--secondary">Мои обращения</NuxtLink></section>
    <section v-if="creator && creator.telegram_linked !== false" v-show="accountView === 'cards'" class="editor-panel editor-content">
      <h2>Уведомления Telegram</h2>
      <p>Сообщения об оплате, открытии открытки, ответе получателя и сроке действия.</p>
      <BaseButton v-if="notifications !== null" variant="secondary" :disabled="notificationBusy" @click="toggleNotifications">{{ notifications ? 'Отключить уведомления' : 'Включить уведомления' }}</BaseButton>
    </section>
    <section v-if="creator" v-show="accountView === 'cards'" class="editor-panel editor-content">
      <h2>Конфиденциальность</h2>
      <p>Удаление аккаунта закрывает все ссылки и удаляет личные послания, ответы, профиль и медиа. Финансовые записи без Telegram-профиля сохраняются для сверки.</p>
      <BaseButton variant="secondary" @click="confirmation = ''; deleteDialog = true">Удалить аккаунт</BaseButton>
    </section>
    <BaseDialog v-model="deleteDialog" title="Удаление аккаунта">
      <p>Это действие необратимо. Оплаченные ссылки также перестанут работать; автоматического возврата не будет.</p>
      <label class="field">Введите DELETE для подтверждения<input v-model="confirmation" class="ui-input" autocomplete="off" placeholder="Введите текст подтверждения"></label>
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseButton :disabled="deleting || confirmation !== 'DELETE'" @click="deleteAccount">Удалить навсегда</BaseButton>
      <BaseButton variant="secondary" :disabled="deleting" @click="deleteDialog = false">Отмена</BaseButton>
    </BaseDialog>
    </main>
  </div>
</template>

<style scoped>
@media (min-width: 760px) {
  .auth-shell:has(> section ~ section) {
    max-width: none;
    grid-template-columns: minmax(0, 1fr);
    align-items: start;
  }

  .auth-shell > :deep(section.editor-panel) {
    min-width: 0;
  }

  .auth-shell:has(> section ~ section) > section:first-child {
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
  }

  .auth-shell:has(> section ~ section) > section:first-child > :is(h1, p) {
    grid-column: 1 / -1;
  }

  .auth-shell:has(> section ~ section) > section:first-child > :deep(.ui-button) {
    grid-row: 3;
    width: auto;
  }

  .auth-shell:has(> section ~ section) > section:first-child > .ui-button--primary {
    grid-column: 2;
  }

  .auth-shell:has(> section ~ section) > section:first-child > :deep(.ui-button--secondary:not(.account-constructor-link)) {
    grid-column: 3;
  }

  .auth-shell:has(> section ~ section) > section:first-child > .account-constructor-link {
    grid-column: 1;
    grid-row: 3;
    justify-self: start;
  }
}
</style>
