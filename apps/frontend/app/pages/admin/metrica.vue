<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw, Download } from '@lucide/vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { MetricaStatus, MetricaCounter, MetricaReport } from '#shared/types/metrica'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Яндекс Метрика' })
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
const report = ref<MetricaReport | null>(null)
const trend = ref<MetricaReport | null>(null)
const tab = ref('overview')
const offset = ref(1)
const pageSize = ref(15)
const today = () => new Date().toISOString().slice(0, 10)
const end = ref(today())
const start = ref(new Date(Date.now() - 29 * 86400000).toISOString().slice(0, 10))
const period = ref(30)
const metricLabels: Record<string, string> = {
  visits: 'Визиты', users: 'Посетители', pageviews: 'Просмотры', bounceRate: 'Отказы',
  avgVisitDurationSeconds: 'Время на сайте', pageDepth: 'Глубина просмотра', newUsers: 'Новые посетители',
  percentNewVisitors: 'Доля новых посетителей', reaches: 'Достижения', goalVisits: 'Целевые визиты', conversionRate: 'Конверсия',
}
const groups = [
  { title: 'Основное', items: [{ key: 'overview', label: 'Обзор' }, { key: 'timeseries', label: 'Динамика' }, { key: 'sources', label: 'Источники' }, { key: 'pages', label: 'Страницы' }, { key: 'goals', label: 'Цели' }] },
  { title: 'Аудитория', items: [{ key: 'countries', label: 'Страны' }, { key: 'regions', label: 'Регионы' }, { key: 'cities', label: 'Города' }, { key: 'newVisitors', label: 'Новые / вернувшиеся' }, { key: 'ages', label: 'Возраст' }, { key: 'gender', label: 'Пол' }, { key: 'languages', label: 'Языки' }, { key: 'frequency', label: 'Частота визитов' }] },
  { title: 'Технологии', items: [{ key: 'devices', label: 'Устройства' }, { key: 'browsers', label: 'Браузеры' }, { key: 'os', label: 'Операционные системы' }, { key: 'screens', label: 'Разрешение экрана' }, { key: 'adblock', label: 'Блокировщики рекламы' }] },
  { title: 'Поведение', items: [{ key: 'hours', label: 'Часы' }, { key: 'weekdays', label: 'Дни недели' }, { key: 'entrances', label: 'Страницы входа' }, { key: 'exits', label: 'Страницы выхода' }, { key: 'depth', label: 'Глубина' }, { key: 'duration', label: 'Длительность визита' }] },
  { title: 'Привлечение', items: [{ key: 'searchEngines', label: 'Поисковые системы' }, { key: 'referrers', label: 'Ссылающиеся сайты' }, { key: 'utmSource', label: 'UTM source' }, { key: 'utmMedium', label: 'UTM medium' }, { key: 'utmCampaign', label: 'UTM campaign' }] },
]
const activeLabel = computed(() => groups.flatMap(group => group.items).find(item => item.key === tab.value)?.label ?? '')
const validPeriod = computed(() => {
  const difference = (Date.parse(end.value) - Date.parse(start.value)) / 86400000
  return Number.isFinite(difference) && difference >= 0 && difference <= 365 && end.value <= today()
})
const formatMetric = (value: number | null | undefined, metric: string) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  if (['bounceRate', 'percentNewVisitors', 'conversionRate'].includes(metric)) return value.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + '%'
  if (metric === 'avgVisitDurationSeconds') return Math.floor(value / 60) + ' мин ' + Math.round(value % 60) + ' с'
  return value.toLocaleString('ru-RU', { maximumFractionDigits: 2 })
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
  finally { busy.value = false }
}
async function loadCounters() {
  counters.value = await $fetch<MetricaCounter[]>(api + '/counters')
  selectedCounter.value = status.value?.counter_id ?? ''
}
async function fetchReport(force = false) {
  if (!status.value?.counter_id) return
  if (!validPeriod.value) { error.value = 'Выберите период не более 366 дней без будущих дат.'; return }
  report.value = null; trend.value = null
  const query = { start: start.value, end: end.value, limit: pageSize.value, offset: offset.value, force }
  report.value = await $fetch<MetricaReport>(api + '/report/' + tab.value, { query })
  if (tab.value === 'overview') {
    try { trend.value = await $fetch<MetricaReport>(api + '/report/timeseries', { query }) }
    catch (caught) { error.value = 'Обзор получен, график недоступен. ' + errorMessage(caught) }
  } else if (tab.value === 'timeseries') {
    trend.value = report.value
  }
}
async function initialize() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/status')
    if (status.value.connected) {
      await loadCounters()
      await fetchReport()
    }
  })
}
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
    oauthUrl.value = ''; report.value = null; trend.value = null
    await loadCounters()
    info.value = 'Яндекс подключён. Выберите счётчик.'
  })
}
async function disconnect() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/disconnect', { method: 'POST' })
    counters.value = []; selectedCounter.value = ''; oauthUrl.value = ''; code.value = ''; report.value = null; trend.value = null
    disconnectDialog.value = false
    info.value = 'Интеграция отключена. При необходимости отзовите доступ в Яндекс ID.'
  })
}
async function saveCounter() {
  await run(async () => {
    status.value = await $fetch<MetricaStatus>(api + '/counter', { method: 'PUT', body: { counter_id: selectedCounter.value } })
    offset.value = 1
    await fetchReport()
  })
}
function refresh(force = false) { return run(() => fetchReport(force)) }
function selectTab(key: string) {
  if (busy.value || key === tab.value) return
  tab.value = key; offset.value = 1
  void refresh()
}
function applyPreset(days: number) {
  period.value = days; end.value = today(); start.value = new Date(Date.parse(end.value) - (days - 1) * 86400000).toISOString().slice(0, 10)
  offset.value = 1; void refresh()
}
function changePage(value: { offset: number, limit: number }) {
  offset.value = value.offset + 1; pageSize.value = value.limit
  if (tab.value !== 'timeseries') void refresh()
}
const tableRows = computed(() => tab.value === 'timeseries' ? (report.value?.rows ?? []).slice(offset.value - 1, offset.value - 1 + pageSize.value) : report.value?.rows ?? [])
const chartRows = computed(() => trend.value?.rows ?? [])
const chartSeries = computed(() => {
  const rows = chartRows.value
  if (!rows.length) return []
  const max = Math.max(1, ...rows.flatMap(row => row.values.map(value => value ?? 0)))
  const colors = ['#a8295e', '#267d91', '#a16b20']
  return (trend.value?.columns ?? []).map((metric, index) => ({
    metric, color: colors[index] ?? '#64748b',
    points: rows.map((row, i) => (24 + (rows.length === 1 ? 276 : i / (rows.length - 1) * 552)) + ',' + (180 - (row.values[index] ?? 0) / max * 150)).join(' '),
  }))
})
const maxTrend = computed(() => Math.max(1, ...chartRows.value.flatMap(row => row.values.map(value => value ?? 0))))
const showTable = computed(() => tab.value !== 'overview' && !!report.value)
function exportCsv() {
  if (!report.value) return
  const escape = (value: string | number | null) => {
    const s = String(value ?? '')
    return '"' + (/^[\t\r\n]|^\s*[=+\-@]/.test(s) ? "'" + s : s).replaceAll('"', '""') + '"'
  }
  const reportRows = tab.value === 'overview' ? [{ label: 'Итого', values: report.value.totals }] : report.value.rows
  const rows = [['Раздел', ...report.value.columns.map(key => metricLabels[key] ?? key)], ...reportRows.map(row => [row.label, ...row.values])]
  const url = URL.createObjectURL(new Blob(['\ufeff' + rows.map(row => row.map(escape).join(';')).join('\r\n')], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'metrica-' + tab.value + '-' + start.value + '-' + end.value + '.csv'; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
onMounted(initialize)
</script>

<template>
  <main class="admin-page metrica-page">
    <AdminPageHeader title="Яндекс Метрика" description="Посещаемость, аудитория, источники и конверсии." />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseButton v-if="error && !status" variant="secondary" :disabled="busy" @click="initialize">Повторить загрузку</BaseButton>
    <BaseNotice v-if="info" kind="success">{{ info }}</BaseNotice>
    <section class="editor-panel editor-content metrica-connection">
      <div class="metrica-heading"><div><h2>Подключение</h2><p class="metrica-muted">{{ !status ? 'Проверка…' : !status.configured ? 'OAuth не настроен' : status.connected ? 'Яндекс подключён' : 'Нет подключения' }}</p></div><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить статус" title="Обновить статус" @click="initialize"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></div>
      <p v-if="status && !status.configured">Настройте OAuth-приложение с правами metrika:read и серверными переменными METRICA_CLIENT_ID, METRICA_CLIENT_SECRET, METRICA_ENCRYPTION_KEY.</p>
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
    <template v-if="status?.connected && status.counter_id">
      <section class="editor-panel editor-content metrica-filters">
        <div class="metrica-heading"><h2>Период отчёта</h2><div class="metrica-actions"><BaseButton icon-only variant="secondary" :loading="busy" :disabled="!validPeriod" aria-label="Обновить данные" title="Обновить данные" @click="refresh(true)"><RefreshCw :size="19" aria-hidden="true" /></BaseButton><BaseButton icon-only variant="secondary" :disabled="busy || !report" aria-label="Скачать CSV" title="Скачать CSV" @click="exportCsv"><Download :size="19" aria-hidden="true" /></BaseButton></div></div>
        <div class="metrica-actions"><button v-for="days in [7, 30, 90, 365]" :key="days" type="button" class="ui-button ui-button--secondary" :aria-pressed="period === days" :disabled="busy" @click="applyPreset(days)">{{ days }} дн.</button></div>
        <form class="metrica-actions" @submit.prevent="offset = 1; refresh()">
          <label class="field">С<input v-model="start" type="date" class="ui-input" :max="end" :disabled="busy" @input="period = 0"></label>
          <label class="field">По<input v-model="end" type="date" class="ui-input" :min="start" :max="today()" :disabled="busy" @input="period = 0"></label>
          <BaseButton type="submit" :disabled="busy || !validPeriod">Применить</BaseButton>
        </form>
      </section>
      <div class="metrica-reports">
        <aside class="editor-panel metrica-nav" aria-label="Отчёты">
          <div v-for="group in groups" :key="group.title"><h3>{{ group.title }}</h3><button v-for="item in group.items" :key="item.key" type="button" :aria-pressed="tab === item.key" :disabled="busy" @click="selectTab(item.key)">{{ item.label }}</button></div>
        </aside>
        <section class="editor-panel editor-content metrica-result">
          <div class="metrica-heading"><h2>{{ activeLabel }}</h2><small class="metrica-muted">{{ start }} — {{ end }}</small></div>
          <p v-if="busy" role="status">Загрузка отчёта…</p>
          <p v-if="report?.sampled" class="metrica-muted">Отчёт построен на выборке<template v-if="report.sample_share != null"> — {{ formatMetric(report.sample_share * 100, 'conversionRate') }}</template>.</p>
          <div v-if="tab === 'overview' && report" class="metrica-metrics">
            <div v-for="(metric, index) in report.columns" :key="metric" class="metrica-metric"><span>{{ metricLabels[metric] || metric }}</span><strong>{{ formatMetric(report.totals[index], metric) }}</strong></div>
          </div>
          <div v-if="chartRows.length && ['overview', 'timeseries'].includes(tab)" class="metrica-chart">
            <h3>Динамика посещаемости</h3>
            <svg viewBox="0 0 600 215" role="img" aria-label="График визитов, посетителей и просмотров">
              <g v-for="i in 5" :key="i"><line x1="24" x2="576" :y1="30 + (i - 1) * 37.5" :y2="30 + (i - 1) * 37.5" stroke="currentColor" opacity=".12" /><text x="24" :y="25 + (i - 1) * 37.5" fill="currentColor" font-size="9">{{ Math.round(maxTrend * (5 - i) / 4) }}</text></g>
              <polyline v-for="series in chartSeries" :key="series.metric" :points="series.points" fill="none" :stroke="series.color" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" />
              <text x="24" y="205" font-size="10" fill="currentColor">{{ chartRows[0]?.label }}</text><text x="576" y="205" text-anchor="end" font-size="10" fill="currentColor">{{ chartRows.at(-1)?.label }}</text>
            </svg>
            <div class="metrica-actions"><span v-for="series in chartSeries" :key="series.metric" class="metrica-legend"><i :style="{ background: series.color }" />{{ metricLabels[series.metric] || series.metric }}</span></div>
          </div>
          <template v-if="showTable && report">
            <div v-if="report.rows.length" class="metrica-table-wrap">
              <table class="metrica-table"><thead><tr><th scope="col">{{ tab === 'timeseries' ? 'Дата' : activeLabel }}</th><th v-for="metric in report.columns" :key="metric" scope="col">{{ metricLabels[metric] || metric }}</th></tr></thead><tbody><tr v-for="(row, index) in tableRows" :key="index"><th scope="row">{{ row.label }}</th><td v-for="(value, column) in row.values" :key="column">{{ formatMetric(value, report.columns[column] || '') }}</td></tr></tbody></table>
            </div>
            <p v-else class="metrica-muted">За выбранный период данных нет.</p>
            <BasePagination :total="tab === 'timeseries' ? report.rows.length : Math.min(report.total_rows, 10000)" :offset="offset - 1" :limit="pageSize" :disabled="busy" @change="changePage" />
          </template>
          <p v-if="!busy && !report && !error" class="metrica-muted">Выберите период и отчёт.</p>
        </section>
      </div>
    </template>
    <p class="metrica-muted">Токены не передаются в браузер. Отчёты кешируются на сервере до 10 минут. Аналитический счётчик на публичные страницы этим разделом не устанавливается.</p>
    <BaseDialog v-model="disconnectDialog" title="Отключение Яндекс Метрики" :close-disabled="busy">
      <p>Удалить сохранённые токены и отключить интеграцию с Яндекс Метрикой?</p>
      <BaseButton :loading="busy" @click="disconnect">Подтвердить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="disconnectDialog = false">Отмена</BaseButton>
    </BaseDialog>
  </main>
</template>

<style scoped>
.metrica-page{display:grid;gap:16px}.metrica-heading,.metrica-actions,.metrica-counter{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.metrica-actions{justify-content:flex-start}.metrica-heading h2{font-size:1.15rem;font-weight:750}.metrica-muted{color:var(--muted);font-size:.84rem}.metrica-connection,.metrica-filters,.metrica-result{min-width:0}.metrica-counter .field{flex:1;min-width:180px}.metrica-actions .field{min-width:140px}.metrica-oauth{border:1px solid var(--line);border-radius:12px;padding:12px;display:grid;gap:12px}.metrica-reports{display:grid;grid-template-columns:190px minmax(0,1fr);gap:14px;align-items:start}.metrica-nav{padding:10px;display:grid;gap:14px}.metrica-nav h3{font-size:.75rem;font-weight:700;color:var(--muted);padding:4px 8px}.metrica-nav button{width:100%;text-align:left;padding:7px 9px;border-radius:8px;font-size:.85rem;cursor:pointer}.metrica-nav button[aria-pressed=true],.metrica-actions button[aria-pressed=true]{background:var(--occasion-soft,#f7eef2);color:var(--brand-primary);font-weight:750}.metrica-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px}.metrica-metric{border:1px solid var(--line);border-radius:14px;padding:14px 12px;display:grid;gap:6px;min-width:0}.metrica-metric span{font-size:.78rem;color:var(--muted)}.metrica-metric strong{font-size:1.25rem;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}.metrica-chart{display:grid;gap:8px}.metrica-chart h3{font-weight:700}.metrica-chart svg{width:100%;height:auto}.metrica-legend{display:inline-flex;align-items:center;gap:5px;font-size:.78rem}.metrica-legend i{width:9px;height:9px;border-radius:50%}.metrica-table-wrap{overflow:auto}.metrica-table{width:100%;border-collapse:collapse;font-size:.86rem}.metrica-table th,.metrica-table td{text-align:left;padding:10px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.metrica-table td{font-variant-numeric:tabular-nums;text-align:right}.metrica-table thead th{color:var(--muted);font-size:.75rem}.metrica-table tbody th{font-weight:550}.metrica-table th:not(:first-child){text-align:right}@media(max-width:850px){.metrica-reports{grid-template-columns:1fr}.metrica-nav{display:flex;overflow-x:auto;gap:16px}.metrica-nav>div{min-width:145px}.metrica-nav button{padding:6px 8px}.metrica-metric strong{font-size:1.12rem}}
</style>
