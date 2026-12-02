<script setup lang="ts">
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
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
const peak = computed(() => Math.max(1, ...(data.value?.daily.map(item => item.live_minor + item.test_minor) ?? [])))
function percent(value: number, total: number) { return total ? Math.round(value / total * 1000) / 10 + '%' : '—' }
function exportReport() {
  if (!data.value) return
  const lines = ['date,live_gross_kopecks,test_gross_kopecks,live_paid,test_paid,live_refunded_kopecks,test_refunded_kopecks,stars_gross_xtr,stars_paid,stars_refunded_xtr', ...data.value.daily.map(row => [row.day, row.live_minor, row.test_minor, row.live_paid, row.test_paid, row.live_refunded_minor, row.test_refunded_minor, row.stars_xtr, row.stars_paid, row.stars_refunded_xtr].join(','))]
  const url = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'payments-' + data.value.start + '.csv'; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Обзор</h1><p v-if="account">Вы вошли как {{ account.login }}.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content">
      <div class="analytics-toolbar"><h2>Аналитика продукта</h2><label>Период <select v-model.number="days" class="ui-input" :disabled="busy" @change="load"><option :value="7">7 дней</option><option :value="30">30 дней</option><option :value="90">90 дней</option></select></label><BaseButton variant="secondary" :disabled="busy" @click="load">Обновить</BaseButton></div>
      <p v-if="busy" role="status">Загрузка показателей…</p>
      <template v-if="data">
        <p>{{ data.start }} — {{ data.end_exclusive }} (конец не включён, UTC)</p>
        <div class="admin-metrics">
          <article class="admin-metric"><span>Подтверждённые реальные оплаты</span><strong>{{ rubles(data.live_minor) }}</strong><small>{{ data.live_paid }} заказов</small></article>
          <article class="admin-metric"><span>Тестовые оплаты</span><strong>{{ rubles(data.test_minor) }}</strong><small>{{ data.test_paid }} заказов</small></article>
          <article class="admin-metric"><span>Пользователи всего</span><strong>{{ data.creators }}</strong></article>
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
        <div class="admin-metrics">
          <article class="admin-metric"><span>Поступления</span><strong>{{ data.stars_xtr }} XTR</strong><small>{{ data.stars_paid }} заказов</small></article>
          <article class="admin-metric"><span>Возвраты</span><strong>{{ data.stars_refunded_xtr }} XTR</strong></article>
          <article class="admin-metric"><span>Поступления за вычетом возвратов</span><strong>{{ data.stars_xtr - data.stars_refunded_xtr }} XTR</strong></article>
        </div>
        <h3>Динамика платежей (RUB)</h3>
        <div class="analytics-chart" role="img" aria-label="Дневные суммы реальных и тестовых оплат">
          <div v-for="row in data.daily" :key="row.day" class="analytics-column" :title="row.day + ': ' + rubles(row.live_minor) + ' / тест ' + rubles(row.test_minor)">
            <span class="analytics-test" :style="{ height: row.test_minor / peak * 100 + '%' }" /><span class="analytics-live" :style="{ height: row.live_minor / peak * 100 + '%' }" />
          </div>
        </div>
        <p><span class="analytics-key analytics-live" /> Реальные · <span class="analytics-key analytics-test" /> Тестовые</p>
        <BaseButton variant="secondary" @click="exportReport">Скачать CSV</BaseButton>
        <h3>Воронка приглашений</h3>
        <div v-for="item in funnel" :key="item.label" class="analytics-funnel"><span>{{ item.label }}</span><strong>{{ item.value }} · {{ percent(item.value, data.funnel.created) }}</strong><div><i :style="{ width: (data.funnel.created ? item.value / data.funnel.created * 100 : 0) + '%' }" /></div></div>
        <p>Принято: {{ data.funnel.accepted }} · Отказано: {{ data.funnel.declined }} · Поздравления прочитаны: {{ data.funnel.finished }}</p>
        <p class="demo-note">Когорта сохранившихся приглашений, созданных за период. Удалённые записи не учитываются. Состояние на момент запроса.</p>
      </template>
    </section>
    <section v-if="stats" class="editor-panel editor-content"><h2>Система</h2><div class="admin-metrics"><article v-for="metric in metrics" :key="metric.label" class="admin-metric"><span>{{ metric.label }}</span><strong>{{ metric.value }}</strong></article></div></section>
  </main>
</template>
