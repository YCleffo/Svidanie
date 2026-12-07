<script setup lang="ts">
import { RefreshCw, Copy } from '@lucide/vue'
import BaseField from '~/components/ui/BaseField.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { MetricaStatus, MetricaCounter } from '#shared/types/metrica'

const emit = defineEmits<{ changed: [status: MetricaStatus | null] }>()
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
const clientId = ref('')
const clientSecret = ref('')
const password = ref('')
const redirectUri = 'https://oauth.yandex.ru/verification_code'
const copyRedirect = async () => {
  try { await navigator.clipboard.writeText(redirectUri); info.value = 'Redirect URI скопирован.' }
  catch { info.value = redirectUri }
}
function errorMessage(caught: unknown) {
  const err = caught as { statusCode?: number, status?: number }
  const statusCode = err?.statusCode ?? err?.status
  if (statusCode === 429) return 'Лимит запросов Яндекса исчерпан. Повторите позже.'
  if (statusCode === 409) return 'Подключение или права счётчика требуют проверки. При необходимости подключитесь заново.'
  if (statusCode === 422) return 'Проверьте выбранный счётчик, код и период отчёта.'
  if (statusCode === 503) return 'Настройки OAuth или серверное хранилище недоступны.'
  if (statusCode === 401 || statusCode === 403) return 'Недостаточно прав или сессия администратора завершилась.'
  return 'Не удалось получить данные Яндекс Метрики. Попробуйте ещё раз.'
}
async function run(action: () => Promise<void>) {
  if (busy.value) return
  busy.value = true; error.value = ''; info.value = ''
  try { await action() }
  catch (caught) { error.value = errorMessage(caught) }
  finally { busy.value = false; emit('changed', status.value) }
}
async function loadCounters() {
  counters.value = await $fetch<MetricaCounter[]>(api + '/counters')
  selectedCounter.value = status.value?.counter_id ?? ''
}
async function initialize() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/status')
    clientId.value = status.value.client_id ?? ''
    if (status.value.connected) await loadCounters()
  })
}
async function saveOAuth() {
  await run(async () => {
    const body = { client_id: clientId.value.trim(), client_secret: clientSecret.value, password: password.value }
    clientSecret.value = ''; password.value = ''
    try {
      status.value = await $fetch<MetricaStatus>(api + '/oauth', { method: 'PUT', body })
      editing.value = false; counters.value = []; selectedCounter.value = ''; oauthUrl.value = ''; code.value = ''
      info.value = 'Ключи сохранены. Подключите Яндекс.'
    } finally { body.client_secret = ''; body.password = '' }
  })
}
onMounted(initialize)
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
  })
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
  })
}
</script>
<template>
<div class="metrica-settings">
<BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
<BaseNotice v-if="info" kind="success">{{ info }}</BaseNotice>
    <section class="editor-panel editor-content metrica-connection">
      <div class="metrica-heading"><div><h2>Подключение</h2><p class="metrica-muted">{{ !status ? 'Проверка…' : !status.configured ? 'OAuth не настроен' : status.connected ? 'Яндекс подключён' : 'Нет подключения' }}</p></div><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить статус" title="Обновить статус" @click="initialize"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></div>
      <details class="metrica-guide" :open="!!status && !status.configured">
        <summary>Как подключить Метрику</summary>
        <ol>
          <li><a href="https://metrika.yandex.ru/" target="_blank" rel="noopener noreferrer">Создайте счётчик</a> для вашего домена. <a href="https://yandex.ru/support/metrica/ru/general/creating-counter.html" target="_blank" rel="noopener noreferrer">Инструкция</a>.</li>
          <li><a href="https://yandex.ru/dev/id/doc/ru/register-api" target="_blank" rel="noopener noreferrer">Создайте OAuth-приложение</a> для API на <a href="https://oauth.yandex.ru/client/new/" target="_blank" rel="noopener noreferrer">Yandex OAuth</a>.</li>
          <li>Выберите доступ <code>metrika:read</code> (чтение статистики), используйте фиксированный Redirect URI:</li>
        </ol>
        <div class="metrica-actions"><code>{{ redirectUri }}</code><BaseButton icon-only variant="secondary" title="Скопировать" aria-label="Скопировать Redirect URI" @click="copyRedirect"><Copy :size="18" /></BaseButton></div>
        <p>Скопируйте Client ID и Client Secret из приложения, сохраните их, затем подключите аккаунт и выберите счётчик.</p>
      </details>
      <BaseNotice v-if="status && !status.vault_available" kind="error">Не настроен серверный ключ шифрования.</BaseNotice>
      <form v-if="status && (!status.configured || editing)" class="editor-content" @submit.prevent="saveOAuth">
        <BaseField v-model="clientId" label="Client ID" placeholder="Client ID" :max-length="128" autocomplete="off" required :disabled="busy" />
        <BasePasswordField v-model="clientSecret" label="Client Secret" maxlength="512" autocomplete="new-password" required :disabled="busy" />
        <BasePasswordField v-model="password" label="Пароль администратора" autocomplete="current-password" required :disabled="busy" />
        <BaseNotice v-if="editing && status.connected">Замена OAuth-ключей сбросит текущее подключение.</BaseNotice>
        <BaseButton type="submit" :loading="busy" :disabled="!status.vault_available || !clientId.trim() || !clientSecret || !password">Сохранить OAuth</BaseButton>
        <BaseButton v-if="editing" variant="secondary" @click="editing = false; clientSecret = ''; password = ''">Отмена</BaseButton>
      </form>
      <BaseButton v-else-if="status?.configured" variant="secondary" :disabled="busy" @click="editing = true">Изменить OAuth-ключи</BaseButton>
      <template v-if="status?.configured">
        <div class="metrica-actions">
          <BaseButton :disabled="busy" @click="connect">{{ status.connected ? 'Подключить другой аккаунт' : 'Подключить Яндекс' }}</BaseButton>
          <BaseButton v-if="status.connected || status.pending" variant="secondary" :disabled="busy" @click="disconnectDialog = true">Отключить</BaseButton>
        </div>
        <div v-if="status.pending" class="metrica-oauth">
          <p>Откройте страницу авторизации Яндекса и вставьте полученный код. Он действует 10 минут.</p>
          <a v-if="oauthUrl" :href="oauthUrl" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--secondary">Открыть Яндекс ↗</a>
          <form class="metrica-actions" @submit.prevent="exchange">
            <BasePasswordField v-model="code"  label="Код подтверждения" maxlength="1024" autocomplete="off" :disabled="busy" placeholder="Вставьте код подтверждения" />
            <BaseButton type="submit" :disabled="busy || !code.trim()">Подтвердить</BaseButton>
          </form>
        </div>
        <div v-if="status.connected" class="metrica-counter">
          <label class="field">Счётчик Метрики<select v-model="selectedCounter" class="ui-input" :disabled="busy"><option value="">Выберите счётчик</option><option v-for="item in counters" :key="item.id" :value="String(item.id)">{{ item.name }} · {{ item.site || item.id }}</option></select></label>
          <BaseButton variant="secondary" :disabled="busy || !selectedCounter || selectedCounter === status.counter_id" @click="saveCounter">Сохранить</BaseButton>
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
.metrica-settings,.metrica-guide{display:grid;gap:12px;min-width:0}.metrica-heading,.metrica-actions,.metrica-counter{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.metrica-heading{justify-content:space-between}.metrica-muted{color:var(--muted);font-size:.84rem}.metrica-counter .field{flex:1;min-width:180px}.metrica-guide ol{padding-inline-start:22px;display:grid;gap:8px}.metrica-guide summary{cursor:pointer}.metrica-guide code{overflow-wrap:anywhere}.metrica-guide[open] summary{margin-bottom:12px}.metrica-oauth{border:1px solid var(--line);border-radius:var(--ui-control-radius);padding:12px;display:grid;gap:12px}
</style>
