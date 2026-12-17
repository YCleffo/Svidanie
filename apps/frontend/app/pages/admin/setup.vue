<script setup lang="ts">
import { CheckCircle, Circle, Send, ShieldCheck, ExternalLink } from '@lucide/vue'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import MetricaConnection from '~/components/admin/MetricaConnection.vue'
import MerchantCredentials from '~/components/admin/MerchantCredentials.vue'
import type { InstallationStatus } from '#shared/types/installation'
import { indexEnabled, siteOrigin } from '#shared/utils/site-seo'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Настройка сервиса' })
const required = useState<boolean>('installation-required', () => false)
const config = useRuntimeConfig().public
const indexingEnabled = indexEnabled(config.indexPublic, siteOrigin(config.siteOrigin))
const state = ref<InstallationStatus | null>(null)
const token = ref('')
const password = ref('')
const finalPassword = ref('')
const previewPassword = ref('')
const confirmLive = ref(false)
const confirmFiscal = ref(false)
const busy = ref(false)
const loading = ref(false)
const error = ref('')
const success = ref('')
const editing = ref(false)
const merchant = useTemplateRef<InstanceType<typeof MerchantCredentials>>('merchant')
const metrica = useTemplateRef<InstanceType<typeof MetricaConnection>>('metrica')
const refreshing = computed(() => loading.value || !!merchant.value?.busy || !!metrica.value?.busy)
const refreshBlocked = computed(() => busy.value || !!metrica.value?.refreshBlocked)
async function refreshPage() { if (!refreshing.value && !refreshBlocked.value) await Promise.all([load(), merchant.value?.refresh(), metrica.value?.refresh()]) }
const options = { timeout: 30000, retry: 0 } as const
let timer: ReturnType<typeof setInterval> | undefined

async function load(silent = false) {
  if (loading.value || busy.value) return
  loading.value = true
  if (!silent) error.value = ''
  try {
    state.value = await $fetch<InstallationStatus>('/api/admin/installation', options)
    required.value = state.value.required
  } catch {
    if (!silent || !state.value) error.value = 'Не удалось получить состояние установки.'
  } finally { loading.value = false }
}
onMounted(() => {
  void load()
  timer = setInterval(() => { if (state.value?.production) void load(true) }, 10000)
})
onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
  token.value = ''; password.value = ''; finalPassword.value = ''; previewPassword.value = ''
})
async function saveTelegram() {
  if (!state.value || busy.value || !token.value || !password.value) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { token: token.value, password: password.value, revision: state.value.telegram_revision }
  token.value = ''; password.value = ''
  try {
    state.value = await $fetch<InstallationStatus>('/api/admin/installation/telegram', { ...options, method: 'PUT', body })
    editing.value = false
    success.value = 'Токен проверен и сохранён. Ожидаем подтверждение работы бота.'
  } catch (caught) {
    const code = (caught as { statusCode?: number }).statusCode
    error.value = code === 401 ? 'Неверный пароль администратора.' : code === 409 ? 'Конфигурация изменилась или требуется тот же бот.' : 'Не удалось подтвердить токен. Проверьте BotFather и отсутствие webhook.'
  } finally { body.token = ''; body.password = ''; busy.value = false }
  await load(true)
}
const steps = computed(() => [
  { title: '1. Реквизиты исполнителя', ready: state.value?.executor_ready, to: '/admin/executor' },
  { title: '2. Брендинг', ready: state.value?.branding_ready, to: '/admin/branding' },
  { title: '3. Telegram', ready: state.value?.telegram_ready, to: '#setup-telegram' },
  { title: '4. Тарифы и дополнительные услуги', ready: state.value?.tariffs_ready, to: '/admin/payments' },
  { title: '5. Юридические документы', ready: state.value?.legal_ready, to: '/admin/legal' },
  { title: '6. ЮKassa', ready: state.value?.payments_configured && state.value.payment_policy_ready, to: '#setup-yookassa' },
  { title: '7. Коммерческие платежи', ready: state.value?.payments_approved, to: '#setup-commercial' },
])
const publicReady = computed(() => !!state.value?.executor_ready && state.value.branding_ready && state.value.tariffs_ready && state.value.legal_ready)
// Коммерческие платежи подтверждаются вручную и не зависят от состояния юридических документов.
const commercialReady = computed(() => !!state.value && state.value.telegram_ready && state.value.payment_policy_ready && state.value.executor_ready && state.value.tariffs_ready)
const canFinish = computed(() => !!state.value && !state.value.required && commercialReady.value && confirmLive.value && confirmFiscal.value && !!finalPassword.value)
const blockers = computed(() => {
  const value = state.value
  if (!value || !value.production || value.payments_approved) return []
  const list: { text: string, to?: string }[] = []
  if (value.required) list.push({ text: 'Откройте сайт для публичной проверки без оплаты.', to: '#setup-preview' })
  if (!value.executor_ready) list.push({ text: 'Заполните реквизиты исполнителя.', to: '/admin/executor' })
  if (!value.tariffs_ready) list.push({ text: 'Настройте тариф публикации.', to: '/admin/payments' })
  if (!value.telegram_ready) list.push({ text: 'Дождитесь проверки Telegram: бот должен быть запущен и получать polling.', to: '#setup-telegram' })
  if (!value.payments_configured) list.push({ text: 'Сохраните ключ рабочего магазина ЮKassa.', to: '#setup-yookassa' })
  else if (!value.payment_policy_ready) list.push({ text: 'Не выполнены серверные условия приёма платежей: проверьте PAYMENT_MODE=yookassa_live, AUTH_ORIGINS, PAYMENT_RETURN_ORIGIN и AUTH_COOKIE_SECURE.', to: '#setup-yookassa' })
  if (!confirmLive.value) list.push({ text: 'Подтвердите готовность рабочего магазина.', to: '#setup-commercial' })
  if (!confirmFiscal.value) list.push({ text: 'Подтвердите настройку фискализации.', to: '#setup-commercial' })
  if (!finalPassword.value) list.push({ text: 'Введите пароль администратора.', to: '#setup-commercial' })
  return list
})
async function openPreview() {
  if (!publicReady.value || !previewPassword.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { password: previewPassword.value }
  previewPassword.value = ''
  try {
    state.value = await $fetch<InstallationStatus>('/api/admin/installation/public-preview', { ...options, method: 'POST', body })
    required.value = state.value.required
    success.value = 'Сайт открыт для посетителей. Приём платежей отключён.'
  } catch { error.value = 'Не удалось открыть сайт. Проверьте пароль, реквизиты, тариф и опубликованные документы.' }
  finally { body.password = ''; busy.value = false }
}
async function complete() {
  if (!canFinish.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { password: finalPassword.value, confirm_live: confirmLive.value, confirm_fiscal: confirmFiscal.value }
  finalPassword.value = ''
  try {
    const result = await $fetch<InstallationStatus>('/api/admin/installation/complete', { ...options, method: 'POST', body })
    state.value = result; required.value = result.required
    if (result.payments_approved) success.value = 'Готовность коммерческих платежей подтверждена.'
  } catch {
    error.value = 'Не удалось завершить установку. Проверьте пароль и готовность всех подключений.'
  } finally { body.password = ''; busy.value = false }
  await load(true)
}
</script>

<template>
  <div class="admin-page">
    <AdminPageHeader title="Настройка сервиса" description="Публичный доступ и коммерческие платежи подтверждаются отдельно." :refresh="refreshPage" :refreshing="refreshing" :refresh-disabled="refreshBlocked" refresh-label="Обновить состояние" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="loading && !state" role="status">Проверяем состояние…</p>
    <template v-if="state">
      <BaseNotice v-if="!state.production">Telegram и оплата настроены через ENV.</BaseNotice>
      <BaseNotice v-else-if="state.required">Сайт закрыт. Его можно открыть для проверки до подключения ЮKассы.</BaseNotice>
      <BaseNotice v-else-if="state.preview" kind="info">Сайт открыт без оплаты. {{ indexingEnabled ? 'Индексация разрешена.' : 'Индексация отключена настройкой сервера.' }}</BaseNotice>
      <BaseNotice v-else kind="success">Сайт открыт. Готовность коммерческих платежей подтверждена. {{ indexingEnabled ? 'Индексация разрешена.' : 'Индексация отключена настройкой сервера.' }}</BaseNotice>
      <BaseNotice v-if="state.production && !state.vault_available" kind="error">На сервере не настроен ключ шифрования интеграций. Обратитесь к администратору сервера.</BaseNotice>
      <nav class="editor-panel editor-content" aria-label="Этапы настройки">
        <NuxtLink v-for="step in steps" :key="step.title" :to="step.to" class="setup-step">
          <component :is="step.ready ? CheckCircle : Circle" :size="18" :class="{ 'setup-ready': step.ready }" aria-hidden="true" />
          <span>{{ step.title }}</span><small>{{ step.ready ? 'Готово' : 'Требует настройки' }}</small>
        </NuxtLink>
      </nav>
      <section v-if="state.production" id="setup-telegram" class="editor-panel editor-content">
        <div class="setup-heading"><Send :size="22" aria-hidden="true" /><div><h2>Telegram</h2><p>{{ state.telegram_username ? '@' + state.telegram_username : 'Бот ещё не подключён' }}</p></div><component :is="state.telegram_ready ? CheckCircle : Circle" :size="21" :class="{ 'setup-ready': state.telegram_ready }" aria-hidden="true" /></div>
        <p>Создайте бота через <a href="https://t.me/BotFather" target="_blank" rel="noopener noreferrer" class="setup-link">BotFather <ExternalLink :size="14" aria-hidden="true" /></a> и вставьте токен. Если нужен главный Mini App, укажите в BotFather публичный HTTPS-адрес сайта.</p>
        <BaseNotice v-if="state.telegram_configured && !state.telegram_ready">Токен сохранён. Проверяем доступность polling и настройки меню. Статус обновляется автоматически.</BaseNotice>
        <form v-if="!state.telegram_configured || editing" class="editor-content" @submit.prevent="saveTelegram">
          <BasePasswordField v-model="token" label="Токен бота" placeholder="123456789:AA…" autocomplete="new-password" required maxlength="256" :disabled="busy || !state.vault_available" />
          <BasePasswordField v-model="password" label="Пароль администратора" autocomplete="current-password" required maxlength="128" :disabled="busy" />
          <BaseButton type="submit" :loading="busy" :disabled="!token || !password || !state.vault_available">Проверить и сохранить</BaseButton>
          <BaseButton v-if="editing" variant="secondary" :disabled="busy" @click="editing = false; token = ''; password = ''">Отмена</BaseButton>
        </form>
        <BaseButton v-else variant="secondary" :disabled="busy || !state.vault_available" @click="editing = true">Обновить токен</BaseButton>
        <small v-if="!state.required">После запуска можно обновить токен того же бота без пересборки контейнеров.</small>
      </section>
      <section v-if="state.production && state.required" id="setup-preview" class="editor-panel editor-content">
        <h2>Предварительный публичный запуск</h2>
        <p>Откройте конструктор, тарифы, документы и контакты для посетителей. Для этого нужны реквизиты, брендинг, тариф и четыре действующие редакции. ЮKассу можно подключить позже.</p>
        <form class="editor-content" @submit.prevent="openPreview">
          <BasePasswordField v-model="previewPassword" label="Пароль администратора" autocomplete="current-password" required :disabled="busy" />
          <BaseButton type="submit" :loading="busy" :disabled="!publicReady || !previewPassword || !state.vault_available">Открыть сайт без оплаты</BaseButton>
        </form>
      </section>
      <MerchantCredentials v-if="state.production" id="setup-yookassa" ref="merchant" title="ЮKassa" @saved="load()" />
      <section v-if="state.production && !state.payments_approved" id="setup-commercial" class="editor-panel editor-content">
        <div class="setup-heading"><ShieldCheck :size="22" aria-hidden="true" /><div><h2>Подтверждение коммерческих платежей</h2></div></div>
        <p>Этот шаг включает рабочие платежи. Выполните его после публичного запуска, проверки Telegram и готовности ЮKассы. Состояние юридических документов подтверждение не блокирует.</p>
        <BaseNotice v-if="!state.legal_ready" kind="info">
          Юридические документы устарели: это не мешает включить платежи, но публичная оферта может отставать от цен.
          <NuxtLink class="setup-link" to="/admin/legal">Обновить документы</NuxtLink>
        </BaseNotice>
        <BaseSwitch v-model="confirmLive" label="Подтверждаю готовность рабочего магазина" description="Договор, способы оплаты и webhook настроены." :disabled="busy" />
        <BaseSwitch v-model="confirmFiscal" label="Подтверждаю настройку фискализации" description="Чеки и возвраты настроены и проверены." :disabled="busy" />
        <BasePasswordField v-model="finalPassword" label="Пароль для подтверждения платежей" autocomplete="current-password" required :disabled="busy" />
        <BaseNotice v-if="blockers.length" kind="info">
          <p>Чтобы кнопка стала доступна:</p>
          <ul class="setup-blockers">
            <li v-for="blocker in blockers" :key="blocker.text"><NuxtLink v-if="blocker.to" :to="blocker.to" class="setup-link">{{ blocker.text }}</NuxtLink><span v-else>{{ blocker.text }}</span></li>
          </ul>
        </BaseNotice>
        <BaseButton :loading="busy" :disabled="!canFinish" @click="complete">Подтвердить готовность платежей</BaseButton>
      </section>
      <MetricaConnection ref="metrica" title="Яндекс Метрика" />
    </template>
  </div>
</template>

<style scoped>
.setup-heading { display: flex; align-items: center; gap: 12px; min-width: 0; }
.setup-heading > div { flex: 1; min-width: 0; }
.setup-heading h2 { margin: 0; font-size: 1.1rem; }
.setup-heading p { margin: 4px 0 0; color: var(--muted); overflow-wrap: anywhere; font-size: .85rem; }
.setup-heading svg, .setup-step svg { flex-shrink: 0; color: var(--muted); }
.setup-heading .setup-ready, .setup-step .setup-ready { color: var(--brand-ink); }
.setup-step { display: grid; grid-template-columns: 18px minmax(0, 1fr) auto; align-items: center; gap: 8px; min-height: 36px; overflow-wrap: anywhere; }
.setup-step:hover span { text-decoration: underline; }
.setup-step small { color: var(--muted); text-align: end; }
.setup-link { display: inline-flex; align-items: center; gap: 5px; color: var(--brand-primary); font-weight: 650; text-decoration: underline; text-underline-offset: 3px; width: fit-content; max-width: 100%; }
.setup-link svg { color: currentColor; flex: none; }
.setup-blockers { margin: 6px 0 0; padding-inline-start: 18px; display: grid; gap: 4px; }
</style>
