<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { Download, Settings } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import type { MetricaStatus, MetricaReport } from '#shared/types/metrica'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Яндекс Метрика' })
const api = '/api/admin/metrica'
const status = ref<MetricaStatus | null>(null)
const busy = ref(false)
const error = ref('')
const report = ref<MetricaReport | null>(null)
const trend = ref<MetricaReport | null>(null)
const tab = ref('overview')
const offset = ref(1)
const pageSize = ref(15)
const today = () => new Date().toISOString().slice(0, 10)
const presetOptions = [7, 30, 90, 365].map(value => ({ value, label: value + ' дн.' }))
function presetDates(days: number) {
  const end = today()
  return { start: new Date(Date.parse(end) - (days - 1) * 86400000).toISOString().slice(0, 10), end }
}
const appliedDates = ref(presetDates(30))
const start = ref(appliedDates.value.start)
const end = ref(appliedDates.value.end)
const period = ref(30)
const dateFormatter = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'short', timeZone: 'UTC' })
const dateLabel = computed(() => [appliedDates.value.start, appliedDates.value.end]
  .map(date => dateFormatter.format(new Date(date))).join(' — '))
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
const activeGroup = computed(() => groups.find(group => group.items.some(item => item.key === tab.value)) ?? groups[0]!)
const activeLabel = computed(() => activeGroup.value.items.find(item => item.key === tab.value)?.label ?? '')
const validPeriod = computed(() => {
  const difference = (Date.parse(end.value) - Date.parse(start.value)) / 86400000
  return Number.isFinite(difference) && difference >= 0 && difference <= 365 && end.value <= today()
})
const formatMetric = (value: number | null | undefined, metric: string) => {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  if (['bounceRate', 'percentNewVisitors', 'conversionRate'].includes(metric)) return value.toLocaleString('ru-RU', { maximumFractionDigits: 2 }) + '%'
  if (metric === 'avgVisitDurationSeconds') {
    const seconds = Math.round(value)
    return Math.floor(seconds / 60) + ' мин ' + seconds % 60 + ' с'
  }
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
  busy.value = true; error.value = ''
  try { await action() }
  catch (caught) { error.value = errorMessage(caught) }
  finally { busy.value = false }
}
async function fetchReport(force = false) {
  if (!status.value?.counter_id) return
  report.value = null; trend.value = null
  const query = { ...appliedDates.value, limit: pageSize.value, offset: offset.value, force }
  const path = api + '/report/' + tab.value
  const result = await $fetch<MetricaReport>(path, { query })
  if (tab.value !== 'overview' && tab.value !== 'timeseries') {
    const lastOffset = Math.floor(Math.max(0, Math.min(result.total_rows, 10000) - 1) / query.limit) * query.limit + 1
    if (query.offset > lastOffset) {
      offset.value = lastOffset
      report.value = await $fetch<MetricaReport>(path, { query: { ...query, offset: lastOffset } })
      return
    }
  }
  report.value = result
  if (tab.value === 'overview') {
    try { trend.value = await $fetch<MetricaReport>(api + '/report/timeseries', { query }) }
    catch (caught) { error.value = 'Обзор получен, график недоступен. ' + errorMessage(caught) }
  } else if (tab.value === 'timeseries') {
    trend.value = report.value
  }
}
async function refreshPage(force = true) {
  await run(async () => {
    const previous = status.value?.counter_id
    status.value = await $fetch<MetricaStatus>(api + '/status')
    if (previous !== status.value.counter_id) offset.value = 1
    if (status.value.connected && status.value.counter_id) await fetchReport(force)
    else { report.value = null; trend.value = null }
  })
}
onMounted(() => refreshPage(false))
function refresh(force = false) { return run(() => fetchReport(force)) }
function selectTab(key: string) {
  if (busy.value || key === tab.value) return
  tab.value = key; offset.value = 1
  void refresh()
}
function applyPreset(days: number) {
  if (busy.value) return
  period.value = days
  const dates = presetDates(days)
  start.value = dates.start
  end.value = dates.end
  applyDates()
}
function applyDates() {
  if (busy.value || !validPeriod.value) return
  appliedDates.value = { start: start.value, end: end.value }
  offset.value = 1
  void refresh()
}
function changePage(value: { offset: number, limit: number }) {
  offset.value = value.offset + 1; pageSize.value = value.limit
  if (tab.value !== 'timeseries') void refresh()
}
const tableRows = computed(() => tab.value === 'timeseries' ? (report.value?.rows ?? []).slice(offset.value - 1, offset.value - 1 + pageSize.value) : report.value?.rows ?? [])
const chartRows = computed(() => trend.value?.rows ?? [])
const maxTrend = computed(() => Math.ceil(Math.max(1, ...chartRows.value.flatMap(row => row.values.map(value => value ?? 0))) / 4) * 4)
const chartSeries = computed(() => {
  const rows = chartRows.value
  if (!rows.length) return []
  const colors = ['#a8295e', '#267d91', '#a16b20']
  return (trend.value?.columns ?? []).map((metric, index) => ({
    metric, color: colors[index] ?? '#64748b',
    points: rows.map((row, i) => (24 + (rows.length === 1 ? 276 : i / (rows.length - 1) * 552)) + ',' + (180 - (row.values[index] ?? 0) / maxTrend.value * 150)).join(' '),
  }))
})
const noTraffic = computed(() => {
  const overview = tab.value === 'overview' ? report.value : null
  return !!overview && ['visits', 'pageviews'].every(metric => overview.totals[overview.columns.indexOf(metric)] === 0)
})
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
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = 'metrica-' + tab.value + '-' + appliedDates.value.start + '-' + appliedDates.value.end + '.csv'
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>

<template>
  <main class="admin-page metrica-page">
    <AdminPageHeader title="Яндекс Метрика" :refresh="refreshPage" :refreshing="busy">
      <template #actions>
        <BaseButton v-if="status?.connected && status.counter_id" icon-only variant="secondary" :disabled="busy || !report" aria-label="Скачать CSV" title="Скачать CSV" @click="exportCsv">
          <Download :size="19" aria-hidden="true" />
        </BaseButton>
      </template>
    </AdminPageHeader>
    <p v-if="busy && !status" role="status">Загрузка Метрики…</p>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section v-if="status && (!status.connected || !status.counter_id)" class="editor-panel editor-content metrica-empty">
      <p>{{ status.connected ? 'Выберите счётчик.' : 'Метрика не подключена.' }}</p>
      <NuxtLink to="/admin/setup" class="ui-button ui-button--primary"><Settings :size="18" aria-hidden="true" />Настроить Метрику</NuxtLink>
    </section>
    <template v-if="status?.connected && status.counter_id">
      <section class="editor-panel editor-content" aria-labelledby="metrica-period">
        <h2 id="metrica-period">Период отчёта</h2>
        <div class="metrica-filters">
          <BaseSegmented class="metrica-presets" label="Быстрый выбор периода" compact :model-value="period" :options="presetOptions" :disabled="busy" @update:model-value="applyPreset" />
          <form class="metrica-dates" @submit.prevent="applyDates">
            <label class="field">
              <span class="field-label">С</span>
              <input v-model="start" type="date" class="ui-input" :max="end || today()" required :disabled="busy" @input="period = 0">
            </label>
            <label class="field">
              <span class="field-label">По</span>
              <input v-model="end" type="date" class="ui-input" :min="start" :max="today()" required :disabled="busy" @input="period = 0">
            </label>
            <BaseButton type="submit" :disabled="busy || !validPeriod">Применить</BaseButton>
          </form>
        </div>
        <p v-if="!validPeriod" class="field-error">Выберите период до 366 дней, без будущих дат.</p>
      </section>
      <section class="editor-panel editor-content">
        <nav class="metrica-navigation" aria-label="Отчёты">
          <div class="metrica-report-picker">
            <div class="metrica-tabs" role="group" aria-label="Категория отчёта">
              <BaseButton v-for="group in groups" :key="group.title" variant="ghost" :aria-pressed="activeGroup === group" :disabled="busy" @click="group.items[0] && activeGroup !== group && selectTab(group.items[0].key)">
                {{ group.title }}
              </BaseButton>
            </div>
            <div class="metrica-tabs metrica-subtabs" role="group" :aria-label="activeGroup.title">
              <BaseButton v-for="item in activeGroup.items" :key="item.key" variant="ghost" :aria-pressed="tab === item.key" :disabled="busy" @click="selectTab(item.key)">
                {{ item.label }}
              </BaseButton>
            </div>
          </div>
          <div class="field metrica-report-select">
            <label for="metrica-report" class="field-label">Отчёт</label>
            <select id="metrica-report" :value="tab" class="ui-input" :disabled="busy" @change="selectTab(($event.target as HTMLSelectElement).value)">
              <optgroup v-for="group in groups" :key="group.title" :label="group.title">
                <option v-for="item in group.items" :key="item.key" :value="item.key">{{ item.label }}</option>
              </optgroup>
            </select>
          </div>
        </nav>
        <div class="metrica-result" :aria-busy="busy">
          <div class="metrica-heading">
            <h2>{{ activeLabel }}</h2>
            <span class="metrica-muted">{{ dateLabel }}</span>
          </div>
          <p v-if="busy" role="status">Загрузка отчёта…</p>
          <p v-if="report?.sampled" class="metrica-muted">Отчёт построен на выборке<template v-if="report.sample_share != null"> — {{ formatMetric(report.sample_share * 100, 'conversionRate') }}</template>.</p>
          <BaseNotice v-if="noTraffic">
            <strong>За выбранный период посещений нет</strong>
            <p>Если счётчик установлен недавно, данные могут появиться с задержкой. Для сбора посещаемости код счётчика должен быть установлен на сайте.</p>
          </BaseNotice>
          <dl v-if="tab === 'overview' && report" class="metrica-metrics">
            <div v-for="(metric, index) in report.columns" :key="metric" class="metrica-metric">
              <dt>{{ metricLabels[metric] || metric }}</dt>
              <dd><strong>{{ formatMetric(report.totals[index], metric) }}</strong></dd>
            </div>
          </dl>
          <div v-if="chartRows.length && !noTraffic" class="metrica-chart">
            <h3>Динамика посещаемости</h3>
            <svg viewBox="0 0 600 215" role="img" aria-label="График визитов, посетителей и просмотров">
              <g v-for="i in 5" :key="i"><line x1="24" x2="576" :y1="30 + (i - 1) * 37.5" :y2="30 + (i - 1) * 37.5" stroke="currentColor" opacity=".12" /><text x="24" :y="25 + (i - 1) * 37.5" fill="currentColor" font-size="9">{{ Math.round(maxTrend * (5 - i) / 4) }}</text></g>
              <polyline v-for="series in chartSeries" :key="series.metric" :points="series.points" fill="none" :stroke="series.color" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" />
              <text x="24" y="205" font-size="10" fill="currentColor">{{ chartRows[0]?.label }}</text><text x="576" y="205" text-anchor="end" font-size="10" fill="currentColor">{{ chartRows.at(-1)?.label }}</text>
            </svg>
            <div class="metrica-legends"><span v-for="series in chartSeries" :key="series.metric" class="metrica-legend"><i :style="{ background: series.color }" />{{ metricLabels[series.metric] || series.metric }}</span></div>
          </div>
          <template v-if="showTable && report">
            <div v-if="report.rows.length" class="metrica-table-wrap" role="region" :aria-label="'Таблица отчёта «' + activeLabel + '»'" tabindex="0">
              <table class="metrica-table"><thead><tr><th scope="col">{{ tab === 'timeseries' ? 'Дата' : activeLabel }}</th><th v-for="metric in report.columns" :key="metric" scope="col">{{ metricLabels[metric] || metric }}</th></tr></thead><tbody><tr v-for="(row, index) in tableRows" :key="index"><th scope="row">{{ row.label }}</th><td v-for="(value, column) in row.values" :key="column">{{ formatMetric(value, report.columns[column] || '') }}</td></tr></tbody></table>
            </div>
            <p v-else class="metrica-muted">За выбранный период данных нет.</p>
            <BasePagination :total="tab === 'timeseries' ? report.rows.length : Math.min(report.total_rows, 10000)" :offset="offset - 1" :limit="pageSize" :disabled="busy" @change="changePage" />
          </template>
          <p v-if="report" class="metrica-muted">Данные в Метрике могут поступать с задержкой до 10 минут.</p>
        </div>
      </section>
    </template>
  </main>
</template>

<style scoped>
.metrica-page {
  display: grid;
  gap: 16px;
  container-type: inline-size;
}

.metrica-empty { justify-items: start; }

.metrica-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  justify-content: space-between;
  gap: 12px 24px;
}

.metrica-presets {
  flex: 1 1 16rem;
  max-width: 21rem;
  margin-inline: 0;
}

.metrica-dates {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) auto;
  align-items: end;
  gap: 8px;
  flex: 0 1 29rem;
  min-width: 0;
}

.metrica-dates .field { min-width: 0; }
.metrica-dates .ui-input { min-width: 0; padding-inline: 9px; }

.metrica-navigation {
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}

.metrica-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.metrica-subtabs { margin-top: 8px; }
.metrica-tabs .ui-button { min-width: 0; text-align: left; }
.metrica-tabs .ui-button[aria-pressed=true] {
  background: color-mix(in srgb, var(--brand-primary) 10%, var(--surface));
  color: var(--brand-ink);
  font-weight: 750;
}

.metrica-report-select { display: none; }

.metrica-result {
  display: grid;
  gap: 14px;
  min-width: 0;
  padding-top: 4px;
}

.metrica-heading {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 12px;
}

.metrica-muted { color: var(--muted); font-size: .84rem; }

.metrica-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.metrica-metric {
  display: grid;
  grid-template-rows: 1fr auto;
  gap: 6px;
  min-width: 0;
  margin: 0;
  padding: clamp(8px, 2cqi, 16px);
  border: 1px solid var(--line);
  border-radius: var(--ui-control-radius);
  overflow-wrap: anywhere;
}

.metrica-metric dt { color: var(--muted); font-size: .82rem; }
.metrica-metric dd { margin: 0; }
.metrica-metric strong {
  font-size: clamp(1.125rem, 3cqi, 1.45rem);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}

.metrica-chart { display: grid; gap: 8px; padding-top: 4px; }
.metrica-chart h3 { font-weight: 700; }
.metrica-chart svg { width: 100%; height: auto; }

.metrica-legends { display: flex; flex-wrap: wrap; gap: 6px 16px; }
.metrica-legend { display: inline-flex; align-items: center; gap: 6px; font-size: .78rem; }
.metrica-legend i { width: 9px; height: 9px; border-radius: 50%; }

.metrica-table-wrap { min-width: 0; overflow: auto; }
.metrica-table { width: 100%; border-collapse: collapse; font-size: .86rem; }

.metrica-table th,
.metrica-table td {
  padding: 10px;
  text-align: left;
  vertical-align: top;
  overflow-wrap: anywhere;
}

.metrica-table thead th,
.metrica-table tr:has(+ tr) > * { border-bottom: 1px solid var(--line); }
.metrica-table thead th { color: var(--muted); font-size: .8rem; }
.metrica-table tbody th { font-weight: 550; }
.metrica-table th:not(:first-child), .metrica-table td { text-align: right; }
.metrica-table td { font-variant-numeric: tabular-nums; }

@container (min-width: 45rem) {
  .metrica-metrics { grid-template-columns: repeat(4, minmax(0, 1fr)); }
}

@container (max-width: 39rem) {
  .metrica-report-picker { display: none; }
  .metrica-report-select { display: grid; }
}

@container (max-width: 31rem) {
  .metrica-presets { max-width: none; }
  .metrica-dates { flex-grow: 1; }
}

@container (max-width: 24rem) {
  .metrica-dates { grid-template-columns: repeat(auto-fit, minmax(min(100%, 8rem), 1fr)); }
  .metrica-dates .ui-button { grid-column: 1 / -1; }
}
</style>
