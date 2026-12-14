<script setup lang="ts">
import { ChevronRight, ExternalLink, BookOpen, ChartNoAxesCombined, KeyRound, Link2, Unlink2, Save, CircleCheck, CircleAlert, LoaderCircle } from '@lucide/vue'
import BaseCopyField from '~/components/ui/BaseCopyField.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { MetricaStatus, MetricaCounter } from '#shared/types/metrica'

withDefaults(defineProps<{ title?: string }>(), { title: "Подключение" })
const emit = defineEmits<{ changed: [status: MetricaStatus | null, force: boolean] }>()
const api = '/api/admin/metrica'
const status = ref<MetricaStatus | null>(null)
const counters = ref<MetricaCounter[]>([])
const selectedCounter = ref('')
const oauthUrl = ref('')
const code = ref('')
const busy = ref(false)
const error = ref('')
const info = ref('')
const disconnectDialog = ref(false)
const editing = ref(false)
const guideOpen = ref(false)
watch([() => status.value?.configured, () => status.value?.connected], ([configured, connected]) => { if (configured !== undefined) guideOpen.value = !configured && !connected })
const clientId = ref('')
const clientSecret = ref('')
const password = ref('')
const redirectUri = 'https://oauth.yandex.ru/verification_code'
function errorMessage(caught: unknown, invalid: string) {
  const err = caught as { statusCode?: number, status?: number, data?: { detail?: string } }
  const statusCode = err?.statusCode ?? err?.status
  const detail = err?.data?.detail
  if (statusCode === 429) return 'Лимит запросов Яндекса исчерпан. Повторите позже.'
  if (statusCode === 409 && detail === 'Yandex rejected the OAuth application credentials') return 'Яндекс отклонил OAuth-приложение. Проверьте Client ID и Client Secret в настройках приложения.'
  if (statusCode === 409 && (detail === 'Yandex rejected the OAuth grant' || detail === 'Start a new OAuth connection')) return 'Код авторизации недействителен или истёк. Подключите Яндекс и получите новый код.'
  if (statusCode === 409 && detail === 'Metrica read permission was not granted') return 'В OAuth-приложении требуется разрешение metrika:read. Добавьте его и подключите Яндекс заново.'
  if (statusCode === 409) return 'Подключение или права счётчика требуют проверки. При необходимости подключитесь заново.'
  if (statusCode === 422 && detail === 'Invalid OAuth client secret') return 'В Client Secret нет ключа или остались недопустимые символы. Скопируйте значение из поля Client Secret в Яндекс OAuth.'
  if (statusCode === 422) return invalid
  if (statusCode === 503) return 'Настройки OAuth или серверное хранилище недоступны.'
  if (statusCode === 401 && detail === 'Invalid credentials') return 'Введите текущий пароль администратора Lovrenta.'
  if (statusCode === 401 || statusCode === 403) return 'Недостаточно прав или сессия администратора завершилась.'
  return 'Не удалось получить данные Яндекс Метрики. Попробуйте ещё раз.'
}
async function run(action: () => Promise<void>, { force = false, invalid = 'Не удалось выполнить действие. Проверьте введённые данные.' } = {}) {
  if (busy.value) return
  busy.value = true; error.value = ''; info.value = ''
  try { await action() }
  catch (caught) { error.value = errorMessage(caught, invalid) }
  finally { busy.value = false; emit('changed', status.value, force) }
}
async function loadCounters() {
  counters.value = await $fetch<MetricaCounter[]>(api + '/counters')
  selectedCounter.value = status.value?.counter_id ?? ''
}
const refreshBlocked = computed(() => editing.value || !!clientSecret.value || !!password.value || !!code.value || (!status.value?.configured && !!clientId.value.trim()) || (!!status.value?.connected && selectedCounter.value !== (status.value.counter_id ?? '')))
async function initialize(force = false) {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/status')
    clientId.value = status.value.client_id ?? ''
    if (status.value.connected) await loadCounters()
  }, { force })
}
async function saveOAuth() {
  await run(async () => {
    const body = { client_id: clientId.value.trim(), client_secret: clientSecret.value.trim(), password: password.value }
    password.value = ''
    try {
      status.value = await $fetch<MetricaStatus>(api + '/oauth', { method: 'PUT', body })
      clientSecret.value = ''
      editing.value = false; counters.value = []; selectedCounter.value = ''; oauthUrl.value = ''; code.value = ''
      info.value = 'Ключи сохранены. Подключите Яндекс.'
    } finally { body.client_secret = ''; body.password = '' }
  }, { invalid: 'Проверьте Client ID и Client Secret. Скопируйте значения из одного приложения Яндекс OAuth.' })
}
onMounted(() => initialize())
defineExpose({ refresh: initialize, busy, refreshBlocked })
onBeforeUnmount(() => { clientSecret.value = ''; password.value = ''; code.value = '' })

async function connect() {
  await run(async () => {
    const result = await $fetch<{ url: string }>(api + '/connect', { method: 'POST' })
    oauthUrl.value = result.url
    status.value = await $fetch<MetricaStatus>(api + '/status')
  })
}
async function exchange() {
  await run(async () => {
    const entered = code.value.trim()
    code.value = ''
    status.value = await $fetch<MetricaStatus>(api + '/exchange', { method: 'POST', body: { code: entered } })
    oauthUrl.value = ''
    await loadCounters()
    info.value = 'Яндекс подключён. Выберите счётчик.'
  }, { invalid: 'Вставьте код подтверждения со страницы Яндекса.' })
}
async function disconnect() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/disconnect', { method: 'POST' })
    counters.value = []; selectedCounter.value = ''; oauthUrl.value = ''; code.value = ''
    disconnectDialog.value = false
    info.value = 'Интеграция отключена. При необходимости отзовите доступ в Яндекс ID.'
  })
}
async function saveCounter() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/counter', { method: 'PUT', body: { counter_id: selectedCounter.value } })
  }, { invalid: 'Этот счётчик недоступен подключённому аккаунту. Выберите другой счётчик.' })
}
</script>
<template>
<div class="metrica-settings">
<BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
<BaseNotice v-if="info" kind="success">{{ info }}</BaseNotice>
    <section class="editor-panel editor-content metrica-connection">
      <div class="metrica-heading"><div class="metrica-heading-main"><ChartNoAxesCombined :size="22" aria-hidden="true" /><div><h2>{{ title }}</h2><p class="metrica-status" :data-connected="!!status?.connected"><component :is="!status ? LoaderCircle : status.connected ? CircleCheck : CircleAlert" :size="15" aria-hidden="true" />{{ !status ? 'Проверка…' : !status.configured ? 'OAuth не настроен' : status.connected ? 'Яндекс подключён' : 'Нет подключения' }}</p></div></div></div>
      <details class="metrica-guide" :open="guideOpen" @toggle="guideOpen = ($event.target as HTMLDetailsElement).open">
        <summary class="ui-disclosure-summary"><ChevronRight class="ui-disclosure-icon" :size="18" aria-hidden="true" /><BookOpen :size="18" aria-hidden="true" /><span>Как подключить Метрику</span></summary>
        <div class="metrica-guide-body">
          <ol class="metrica-steps">
            <li><div><strong>Создайте счётчик</strong><p>Укажите публичный домен сайта.</p><div class="metrica-links"><a href="https://metrika.yandex.ru/" target="_blank" rel="noopener noreferrer">Яндекс Метрика <ExternalLink :size="14" aria-hidden="true" /></a><a href="https://yandex.ru/support/metrica/ru/general/creating-counter.html" target="_blank" rel="noopener noreferrer">Инструкция <ExternalLink :size="14" aria-hidden="true" /></a></div></div></li>
            <li><div><strong>Создайте OAuth-приложение</strong><p>Разрешение: <code>metrika:read</code>.</p><div class="metrica-links"><a href="https://oauth.yandex.ru/client/new/" target="_blank" rel="noopener noreferrer">Создать приложение <ExternalLink :size="14" aria-hidden="true" /></a><a href="https://yandex.ru/dev/id/doc/ru/register-api" target="_blank" rel="noopener noreferrer">Инструкция <ExternalLink :size="14" aria-hidden="true" /></a></div></div></li>
            <li><div><BaseCopyField label="Redirect URI" :value="redirectUri" /></div></li>
            <li><div><strong>Подключите аккаунт</strong><p>Сохраните ключи с текущим паролем администратора Lovrenta. Войдите в аккаунт Яндекса, у которого есть доступ к счётчику, и вставьте полученный код.</p></div></li>
          </ol>
        </div>
      </details>
      <BaseNotice v-if="status && !status.vault_available" kind="error">Не настроен серверный ключ шифрования.</BaseNotice>
      <form v-if="status && (!status.configured || editing)" class="editor-content metrica-key-form" @submit.prevent="saveOAuth">
        <BaseField v-model="clientId" label="Client ID" placeholder="Client ID" :max-length="128" autocomplete="off" required :disabled="busy" />
        <BasePasswordField v-model="clientSecret" label="Client Secret" placeholder="Client Secret" maxlength="512" autocomplete="new-password" required :disabled="busy" />
        <BasePasswordField v-model="password" label="Пароль администратора" maxlength="128" autocomplete="current-password" required :disabled="busy" />
        <BaseNotice v-if="editing && status.connected">Замена OAuth-ключей сбросит текущее подключение.</BaseNotice>
        <BaseButton type="submit" :loading="busy" :disabled="!status.vault_available || !clientId.trim() || !clientSecret.trim() || !password"><Save :size="18" aria-hidden="true" />Сохранить OAuth</BaseButton>
        <BaseButton v-if="editing" variant="secondary" :disabled="busy" @click="editing = false; clientSecret = ''; password = ''">Отмена</BaseButton>
      </form>
      <BaseButton v-else-if="status?.configured" variant="secondary" :disabled="busy" @click="editing = true"><KeyRound :size="18" aria-hidden="true" />Изменить OAuth-ключи</BaseButton>
      <template v-if="status?.configured">
        <div class="metrica-actions ui-action-group">
          <BaseButton :disabled="busy" @click="connect"><Link2 :size="18" aria-hidden="true" />{{ status.connected ? 'Подключить другой аккаунт' : 'Подключить Яндекс' }}</BaseButton>
          <BaseButton v-if="status.connected || status.pending" variant="secondary" :disabled="busy" @click="disconnectDialog = true"><Unlink2 :size="18" aria-hidden="true" />Отключить</BaseButton>
        </div>
        <div v-if="status.pending" class="metrica-oauth">
          <p>Код подтверждения действует 10 минут.</p>
          <a v-if="oauthUrl" :href="oauthUrl" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--secondary">Открыть Яндекс <ExternalLink :size="18" aria-hidden="true" /></a>
          <form class="metrica-actions" @submit.prevent="exchange">
            <BasePasswordField v-model="code"  label="Код подтверждения" maxlength="1024" autocomplete="off" :disabled="busy" placeholder="Вставьте код подтверждения" />
            <BaseButton type="submit" :disabled="busy || !code.trim()">Подтвердить</BaseButton>
          </form>
        </div>
        <div v-if="status.connected" class="metrica-counter">
          <label class="field">Счётчик Метрики<select v-model="selectedCounter" class="ui-input" :disabled="busy"><option value="">Выберите счётчик</option><option v-for="item in counters" :key="item.id" :value="String(item.id)">{{ item.name }} · {{ item.site || item.id }}</option></select></label>
          <BaseButton variant="secondary" :disabled="busy || !selectedCounter || selectedCounter === status.counter_id" @click="saveCounter"><Save :size="18" aria-hidden="true" />Сохранить</BaseButton>
        </div>
        <small v-if="status.expires_at" class="metrica-muted">Токен действует до {{ new Date(status.expires_at).toLocaleString('ru-RU') }}. Обновляется сервером автоматически, если доступно.</small>
      </template>
    </section>
    <BaseDialog v-model="disconnectDialog" title="Отключение Яндекс Метрики" :close-disabled="busy">
      <p>Удалить сохранённые токены и отключить интеграцию с Яндекс Метрикой?</p>
      <BaseButton :loading="busy" @click="disconnect">Подтвердить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="disconnectDialog = false">Отмена</BaseButton>
    </BaseDialog>
</div>
</template>
<style scoped>
.metrica-settings { display: grid; gap: 12px; min-width: 0; }
.metrica-connection { min-width: 0; container-type: inline-size; }
.metrica-heading, .metrica-heading-main, .metrica-actions, .metrica-counter { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; min-width: 0; }
.metrica-heading { justify-content: space-between; }
.metrica-heading-main { flex: 1; flex-wrap: nowrap; gap: 12px; }
.metrica-heading-main > svg { flex: none; color: var(--brand-primary); }
.metrica-heading-main h2 { margin: 0; }
.metrica-muted, .metrica-status { color: var(--muted); font-size: .84rem; }
.metrica-status { display: flex; align-items: center; gap: 6px; margin-top: 4px; }
.metrica-status svg { flex: none; }
.metrica-status[data-connected=true] { color: var(--brand-ink, var(--brand-primary)); }
.metrica-guide { min-width: 0; border: 1px solid var(--line); border-radius: var(--ui-control-radius); background: var(--page); overflow: hidden; }
.metrica-guide > summary { min-height: var(--ui-control-height); padding: 10px 14px; font-weight: 650; color: var(--brand-primary); }
.metrica-guide > summary:hover { background: color-mix(in srgb, var(--brand-primary) 6%, transparent); }
.metrica-guide > summary:focus-visible { outline-offset: -3px; }
.metrica-guide[open] > summary { border-bottom: 1px solid var(--line); }
.metrica-guide-body { padding: 14px; }
.metrica-steps { display: grid; gap: 16px; margin: 0; padding: 0; list-style: none; counter-reset: metrica-step; }
.metrica-steps > li { display: grid; grid-template-columns: 26px minmax(0, 1fr); gap: 10px; counter-increment: metrica-step; }
.metrica-steps > li::before { content: counter(metrica-step); display: grid; place-items: center; width: 26px; height: 26px; border-radius: 8px; background: color-mix(in srgb, var(--brand-primary) 10%, white); color: var(--brand-primary); font-weight: 650; font-size: .8rem; }
.metrica-steps > li > div { display: grid; gap: 5px; min-width: 0; }
.metrica-steps strong { font-weight: 650; }
.metrica-steps p { margin: 0; color: var(--muted); font-size: .85rem; line-height: 1.5; }
.metrica-links { display: flex; flex-wrap: wrap; gap: 4px 14px; }
.metrica-links a { display: inline-flex; align-items: center; gap: 5px; min-height: 32px; font-weight: 650; color: var(--brand-primary); text-decoration: underline; text-underline-offset: 3px; }
.metrica-links svg { flex: none; }
.metrica-counter .field, .metrica-oauth .field { flex: 1 1 180px; min-width: 0; }
.metrica-counter, .metrica-oauth form { align-items: end; }
.metrica-oauth { border: 1px solid var(--line); border-radius: var(--ui-control-radius); padding: 12px; display: grid; gap: 12px; }
.metrica-key-form { align-items: start; }
@container (min-width: 560px) {
  .metrica-key-form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .metrica-key-form > :deep(:nth-child(n+3)) { grid-column: 1 / -1; }
  .metrica-key-form > :deep(.ui-button) { justify-self: start; }
}
@container (max-width: 359px) {
  .metrica-guide-body { padding: 10px; }
  .metrica-steps > li { gap: 7px; }
  .metrica-actions > :deep(.ui-button), .metrica-counter > :deep(.ui-button) { width: 100%; }
}
</style>
