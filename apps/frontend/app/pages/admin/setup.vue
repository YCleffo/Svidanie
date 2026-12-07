<script setup lang="ts">
import { CheckCircle, Circle, Send, ShieldCheck, ExternalLink, FileText } from '@lucide/vue'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import MetricaConnection from '~/components/admin/MetricaConnection.vue'
import MerchantCredentials from '~/components/admin/MerchantCredentials.vue'
import type { InstallationStatus } from '#shared/types/installation'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Настройка сервиса' })
const required = useState<boolean>('installation-required', () => false)
const state = ref<InstallationStatus | null>(null)
const token = ref('')
const password = ref('')
const finalPassword = ref('')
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
  token.value = ''; password.value = ''; finalPassword.value = ''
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
const canFinish = computed(() => !!state.value?.telegram_ready && !!state.value.payment_policy_ready && !!state.value.legal_ready && confirmLive.value && confirmFiscal.value && !!finalPassword.value)
async function complete() {
  if (!canFinish.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { password: finalPassword.value, confirm_live: confirmLive.value, confirm_fiscal: confirmFiscal.value }
  finalPassword.value = ''
  try {
    const result = await $fetch<InstallationStatus>('/api/admin/installation/complete', { ...options, method: 'POST', body })
    state.value = result; required.value = result.required
    if (!result.required) success.value = 'Настройка завершена. Сервис открыт для посетителей.'
  } catch {
    error.value = 'Не удалось завершить установку. Проверьте пароль и готовность всех подключений.'
  } finally { body.password = ''; busy.value = false }
  await load(true)
}
</script>

<template>
  <div class="admin-page">
    <AdminPageHeader title="Настройка сервиса" :refresh="refreshPage" :refreshing="refreshing" :refresh-disabled="refreshBlocked" refresh-label="Обновить состояние" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="loading && !state" role="status">Проверяем состояние…</p>
    <template v-if="state">
      <BaseNotice v-if="!state.production">Telegram и оплата настроены через ENV.</BaseNotice>
      <BaseNotice v-else-if="state.required">Сайт закрыт для посетителей до завершения всех обязательных шагов.</BaseNotice>
      <BaseNotice v-else kind="success">Настройка завершена.</BaseNotice>
      <BaseNotice v-if="state.production && !state.vault_available" kind="error">На сервере не настроен ключ шифрования интеграций. Обратитесь к администратору сервера.</BaseNotice>
      <section v-if="state.production" class="editor-panel editor-content">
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
      <MerchantCredentials v-if="state.production" ref="merchant" title="ЮKassa" @saved="load()" />
      <MetricaConnection ref="metrica" title="Яндекс Метрика" />
      <section v-if="state.production && state.required" class="editor-panel editor-content">
        <div class="setup-heading"><ShieldCheck :size="22" aria-hidden="true" /><div><h2>Готовность к запуску</h2></div></div>
        <div class="setup-check"><component :is="state.telegram_ready ? CheckCircle : Circle" :size="18" :class="{ 'setup-ready': state.telegram_ready }" aria-hidden="true" /> Telegram работает</div>
        <div class="setup-check"><component :is="state.payment_policy_ready ? CheckCircle : Circle" :size="18" :class="{ 'setup-ready': state.payment_policy_ready }" aria-hidden="true" /> ЮKassa и серверный платёжный режим готовы</div>
        <div class="setup-check"><component :is="state.legal_ready ? CheckCircle : Circle" :size="18" :class="{ 'setup-ready': state.legal_ready }" aria-hidden="true" /> Юридические документы опубликованы</div>
        <NuxtLink to="/admin/legal" class="setup-link"><FileText :size="16" aria-hidden="true" />Проверить документы и реквизиты</NuxtLink>
        <BaseSwitch v-model="confirmLive" label="Подтверждаю готовность рабочего магазина" description="Договор, способы оплаты и webhook настроены." :disabled="busy" />
        <BaseSwitch v-model="confirmFiscal" label="Подтверждаю настройку фискализации" description="Чеки и возвраты настроены и проверены." :disabled="busy" />
        <BasePasswordField v-model="finalPassword" label="Пароль администратора" autocomplete="current-password" required :disabled="busy" />
        <BaseButton block :loading="busy" :disabled="!canFinish" @click="complete">Завершить настройку и открыть сайт</BaseButton>
      </section>
      <BaseButton v-if="state.production && !state.required" block @click="navigateTo('/admin')">Перейти в управление</BaseButton>
    </template>
  </div>
</template>

<style scoped>
.setup-heading { display: flex; align-items: center; gap: 12px; min-width: 0; }
.setup-heading > div { flex: 1; min-width: 0; }
.setup-heading h2 { margin: 0; font-size: 1.1rem; }
.setup-heading p { margin: 4px 0 0; color: var(--muted); overflow-wrap: anywhere; font-size: .85rem; }
.setup-heading svg, .setup-check svg { flex-shrink: 0; color: var(--muted); }
.setup-heading .setup-ready, .setup-check .setup-ready { color: var(--brand-ink); }
.setup-check { display: flex; align-items: center; gap: 8px; }
.setup-link { display: inline-flex; align-items: center; gap: 5px; color: var(--brand-primary); font-weight: 650; text-decoration: underline; text-underline-offset: 3px; width: fit-content; max-width: 100%; }
.setup-link svg { color: currentColor; flex: none; }
</style>
