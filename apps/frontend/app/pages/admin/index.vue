<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw, Download } from '@lucide/vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseAnalyticsChart from '~/components/ui/BaseAnalyticsChart.vue'
import ConversionBreakdown from '~/components/admin/ConversionBreakdown.vue'
import { rubles } from '#shared/types/payments'
import type { AccountView, AdminOverview, AdminAnalytics } from '#shared/types/admin'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Управление' })
const account = useState<AccountView | null>('admin-account', () => null)
const stats = ref<AdminOverview | null>(null)
const data = ref<AdminAnalytics | null>(null)
const days = ref(30)
const busy = ref(false)
const error = ref('')
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const [overview, analytics] = await Promise.all([$fetch<AdminOverview>('/api/admin/overview'), $fetch<AdminAnalytics>('/api/admin/analytics', { query: { days: days.value } })])
    stats.value = overview; data.value = analytics
  } catch { error.value = 'Не удалось загрузить показатели.' }
  finally { busy.value = false }
}
onMounted(load)
const metrics = computed(() => stats.value ? [
  { label: 'Администраторы', value: stats.value.accounts },
  { label: 'Активные аккаунты', value: stats.value.active_accounts },
  { label: 'Действующие сессии', value: stats.value.active_sessions },
  { label: 'Записи журнала', value: stats.value.audit_events },
  { label: 'Версия бренда', value: stats.value.branding_revision },
] : [])
const funnel = computed(() => data.value ? [
  { label: 'Создано', value: data.value.funnel.created },
  { label: 'Опубликовано', value: data.value.funnel.published },
  { label: 'Открыто', value: data.value.funnel.opened },
  { label: 'С ответом', value: data.value.funnel.accepted + data.value.funnel.declined + data.value.funnel.finished },
] : [])
const dates = computed(() => data.value?.daily.map(row => row.day) ?? [])
const shortPeriod = computed(() => {
  const report = data.value
  if (!report) return ''
  const includeYear = report.start.slice(0, 4) !== report.end_exclusive.slice(0, 4)
  const format = (date: string) => date.slice(8, 10) + '.' + date.slice(5, 7) + (includeYear ? '.' + date.slice(2, 4) : '')
  return format(report.start) + ' — ' + format(report.end_exclusive)
})
const charts = computed(() => {
  const daily = data.value?.daily ?? []
  return [
    { title: 'Реальные платежи', unit: 'rub', series: [
      { label: 'Поступления', tone: 'primary', values: daily.map(row => row.live_minor / 100) },
      { label: 'Возвраты', tone: 'secondary', values: daily.map(row => row.live_refunded_minor / 100) },
    ] },
    { title: 'Тестовые платежи', unit: 'rub', series: [
      { label: 'Поступления', tone: 'primary', values: daily.map(row => row.test_minor / 100) },
      { label: 'Возвраты', tone: 'secondary', values: daily.map(row => row.test_refunded_minor / 100) },
    ] },
    { title: 'Динамика Telegram Stars', unit: 'xtr', series: [
      { label: 'Поступления', tone: 'primary', values: daily.map(row => row.stars_xtr) },
      { label: 'Возвраты', tone: 'secondary', values: daily.map(row => row.stars_refunded_xtr) },
    ] },
    { title: 'Количество оплат', unit: 'count', series: [
      { label: 'Реальные', tone: 'primary', values: daily.map(row => row.live_paid) },
      { label: 'Тестовые', tone: 'secondary', values: daily.map(row => row.test_paid) },
      { label: 'Stars', tone: 'tertiary', values: daily.map(row => row.stars_paid) },
    ] },
  ] as const
})
const responses = computed(() => data.value ? [
  { label: 'Принято', value: data.value.funnel.accepted, tone: 'accepted' },
  { label: 'Отказано', value: data.value.funnel.declined, tone: 'declined' },
  { label: 'Поздравления прочитаны', value: data.value.funnel.finished, tone: 'finished' },
  { label: 'Открыто без ответа', value: Math.max(0, data.value.funnel.opened - data.value.funnel.accepted - data.value.funnel.declined - data.value.funnel.finished), tone: 'unanswered' },
] : [])
function percent(value: number, total: number) { return total ? Math.round(value / total * 1000) / 10 + '%' : '—' }
function exportReport() {
  if (!data.value) return
  const lines = ['date,live_gross_kopecks,test_gross_kopecks,live_paid,test_paid,live_refunded_kopecks,test_refunded_kopecks,stars_gross_xtr,stars_paid,stars_refunded_xtr', ...data.value.daily.map(row => [row.day, row.live_minor, row.test_minor, row.live_paid, row.test_paid, row.live_refunded_minor, row.test_refunded_minor, row.stars_xtr, row.stars_paid, row.stars_refunded_xtr].join(','))]
  const url = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'payments-' + data.value.start + '.csv'; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>
<template>
  <main class="admin-page overview-page">
    <AdminPageHeader title="Обзор" :description="account ? 'Вы вошли как ' + account.login + '.' : ''" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content" aria-labelledby="overview-analytics">
      <h2 id="overview-analytics" class="sr-only">Аналитика продукта</h2>
      <div class="overview-toolbar"><p v-if="data" class="overview-period" :title="data.start + ' — ' + data.end_exclusive + ' (UTC, конец не включён)'">{{ shortPeriod }}</p><div class="overview-controls"><select v-model.number="days" class="ui-input" aria-label="Период" title="Количество дней" :disabled="busy" @change="load"><option :value="7">7</option><option :value="30">30</option><option :value="90">90</option></select><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></div></div>
      <p v-if="busy" role="status">Загрузка показателей…</p>
      <template v-if="data">
        <div class="admin-metrics">
          <article class="admin-metric"><span>Подтверждённые реальные оплаты</span><strong>{{ rubles(data.live_minor) }}</strong><small>{{ data.live_paid }} заказов</small></article>
          <article class="admin-metric"><span>Тестовые оплаты</span><strong>{{ rubles(data.test_minor) }}</strong><small>{{ data.test_paid }} заказов</small></article>
          <article class="admin-metric"><span>Пользователи всего</span><strong>{{ data.creators }}</strong><small>Создали открытки: {{ data.active_creators }}</small></article>
          <article class="admin-metric"><span>Ожидают оплаты / проверки</span><strong>{{ data.pending }} / {{ data.review }}</strong></article>
        </div>
        <p class="demo-note">Валовые подтверждённые суммы. Возвраты учитываются отдельно по дате регистрации; остаток после возвратов не учитывает комиссии и не является бухгалтерской прибылью. Тестовые платежи не входят в реальные.</p>
        <div class="admin-metrics">
          <article class="admin-metric"><span>Реальные возвраты</span><strong>{{ rubles(data.live_refunded_minor) }}</strong></article>
          <article class="admin-metric"><span>Реальные поступления за вычетом возвратов</span><strong>{{ rubles(data.live_minor - data.live_refunded_minor) }}</strong></article>
          <article class="admin-metric"><span>Тестовые возвраты</span><strong>{{ rubles(data.test_refunded_minor) }}</strong></article>
          <article class="admin-metric"><span>Тестовый остаток</span><strong>{{ rubles(data.test_minor - data.test_refunded_minor) }}</strong></article>
        </div>
        <h3>Telegram Stars (XTR)</h3>
        <div class="admin-metrics overview-metrics-three">
          <article class="admin-metric"><span>Поступления</span><strong>{{ data.stars_xtr }} XTR</strong><small>{{ data.stars_paid }} заказов</small></article>
          <article class="admin-metric"><span>Возвраты</span><strong>{{ data.stars_refunded_xtr }} XTR</strong></article>
          <article class="admin-metric"><span>Поступления за вычетом возвратов</span><strong>{{ data.stars_xtr - data.stars_refunded_xtr }} XTR</strong></article>
        </div>
        <div class="overview-heading"><h3>Динамика платежей</h3><BaseButton icon-only variant="secondary" :disabled="busy" aria-label="Скачать CSV" title="Скачать CSV" @click="exportReport"><Download :size="19" aria-hidden="true" /></BaseButton></div>
        <div class="overview-charts">
          <BaseAnalyticsChart v-for="chart in charts" :key="chart.title" :title="chart.title" :unit="chart.unit" :dates="dates" :series="chart.series" />
        </div>
        <div class="overview-charts">
          <section class="overview-distribution" aria-label="Воронка приглашений">
            <h3>Воронка приглашений</h3>
            <div v-for="item in funnel" :key="item.label" class="analytics-funnel"><span>{{ item.label }}</span><strong>{{ item.value }} · {{ percent(item.value, data.funnel.created) }}</strong><div><i :style="{ width: (data.funnel.created ? item.value / data.funnel.created * 100 : 0) + '%' }" /></div></div>
            <p class="demo-note">Доля от созданных открыток за период.</p>
          </section>
          <section class="overview-distribution" aria-label="Результаты открытий">
            <h3>Результаты открытий</h3>
            <div class="response-stack" role="img" :aria-label="responses.map(item => item.label + ': ' + item.value).join(', ')">
              <span v-for="item in responses" :key="item.label" :data-tone="item.tone" :style="{ flexGrow: item.value }" />
            </div>
            <p v-if="!data.funnel.opened" class="demo-note">Пока нет открытых открыток.</p>
            <div v-for="item in responses" :key="item.label" class="response-row"><span><i :data-tone="item.tone" />{{ item.label }}</span><strong>{{ item.value }} · {{ percent(item.value, data.funnel.opened) }}</strong></div>
            <p class="demo-note">Доля от открытых открыток за период.</p>
          </section>
        </div>
        <ConversionBreakdown :report="data" :disabled="busy" />
        <footer class="overview-footer demo-note"><p>Когорта сохранившихся приглашений, созданных за период. Удалённые записи не учитываются. Состояние на момент запроса.</p><p>Период: UTC, конечная дата не включена.</p></footer>
      </template>
    </section>
    <section v-if="stats" class="editor-panel editor-content"><h2>Система</h2><div class="admin-metrics overview-metrics-system"><article v-for="metric in metrics" :key="metric.label" class="admin-metric"><span>{{ metric.label }}</span><strong>{{ metric.value }}</strong></article></div></section>
  </main>
</template>

<style scoped>
.overview-page{container-type:inline-size}
.overview-page .admin-metrics{grid-template-columns:minmax(0,1fr);grid-auto-rows:1fr}
.overview-page .admin-metric{grid-template-columns:minmax(0,1fr);grid-template-rows:auto 1fr auto;align-content:start;align-items:start;min-width:0;min-height:112px;gap:6px;overflow-wrap:anywhere}
.overview-page .admin-metric strong{align-self:center;min-width:0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.overview-page .admin-metric small{color:var(--muted)}
@container (min-width:560px){
  .overview-page .admin-metrics{grid-template-columns:repeat(2,minmax(0,1fr))}
  .overview-page .overview-metrics-three{grid-template-columns:repeat(3,minmax(0,1fr))}
}
@container (min-width:960px){
  .overview-page .admin-metrics{grid-template-columns:repeat(4,minmax(0,1fr))}
  .overview-page .overview-metrics-three{grid-template-columns:repeat(3,minmax(0,1fr))}
  .overview-page .overview-metrics-system{grid-template-columns:repeat(5,minmax(0,1fr))}
  .overview-page .overview-charts{grid-template-columns:repeat(2,minmax(0,1fr))}
}
.overview-toolbar{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.overview-footer{display:grid;gap:8px;min-width:0}.overview-period{color:var(--muted);font-size:.82rem;font-variant-numeric:tabular-nums;white-space:nowrap}.overview-controls{display:flex;align-items:center;gap:8px;flex:0 0 auto;min-width:0;margin-inline-start:auto}.overview-controls select{width:auto;min-width:0;white-space:nowrap}.overview-heading{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.overview-charts{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;align-items:stretch;min-width:0}
.overview-distribution{display:grid;gap:14px;padding:16px;border:1px solid var(--line);border-radius:var(--ui-control-radius);min-width:0}
.overview-distribution h3{font-weight:750}
.analytics-funnel i{background:var(--brand-primary)}
.response-stack{display:flex;height:16px;border-radius:6px;overflow:hidden;background:var(--line)}
.response-stack span{flex-basis:0;min-width:0}
[data-tone=accepted]{background:#39816b}
[data-tone=declined]{background:#b45b69}
[data-tone=finished]{background:#557d9c}
[data-tone=unanswered]{background:#b6a99f}
.response-row{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.response-row span{display:inline-flex;align-items:center;gap:8px;min-width:0}
.response-row i{width:10px;height:10px;border-radius:3px;flex:none}
.response-row strong{font-variant-numeric:tabular-nums}
</style>