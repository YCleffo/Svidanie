<script setup lang="ts">
import { Download, ArrowUpDown } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AdminAnalytics, ConversionFunnel } from '#shared/types/admin'

const props = defineProps<{ report: AdminAnalytics, disabled?: boolean }>()
const rate = (n: number, d: number) => d ? (n / d * 100).toLocaleString('ru-RU', { maximumFractionDigits: 1 }) + '%' : '—'
const rows = computed(() => [
  { label: 'Начали оплату публикации', n: props.report.funnel.checkout, d: props.report.funnel.created },
  { label: 'Подтверждена реальная оплата', n: props.report.funnel.paid, d: props.report.funnel.checkout },
  { label: 'Подтверждена тестовая оплата', n: props.report.funnel.paid_test, d: props.report.funnel.checkout },
  { label: 'Открытия от опубликованных', n: props.report.funnel.opened, d: props.report.funnel.published },
  { label: 'Ответы от открытых', n: answered(props.report.funnel), d: props.report.funnel.opened },
])
function answered(funnel: ConversionFunnel) { return funnel.accepted + funnel.declined + funnel.finished }
const sort = ref<'created' | 'paid' | 'opened'>('created')
const offset = ref(0)
const limit = ref(15)
const sorted = computed(() => [...props.report.templates].sort((a,b) => b.funnel[sort.value] - a.funnel[sort.value] || a.template_id.localeCompare(b.template_id)))
const visible = computed(() => sorted.value.slice(offset.value, offset.value + limit.value))
watch(() => props.report, () => { offset.value = 0 })
function changePage(value: { offset: number, limit: number }) { offset.value = value.offset; limit.value = value.limit }
function exportCsv() {
  const csv = ['template_id,created,checkout,paid_live_or_stars,paid_test,published,opened,answered',
    ...sorted.value.map(({ template_id, funnel: f }) => [template_id, f.created, f.checkout, f.paid, f.paid_test, f.published, f.opened, answered(f)].join(','))].join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = 'conversion-' + props.report.start + '.csv'; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>
<template>
  <section class="conversion-section editor-content" aria-labelledby="conversion-title">
    <h3 id="conversion-title">Конверсия открыток</h3>
    <p class="demo-note">Каждая открытка считается один раз. Подтверждённая оплата — запись захвата средств за публикацию, включая последующие возвраты. Stars и реальные рублёвые оплаты считаются вместе только по количеству, не по сумме.</p>
    <div class="conversion-rates">
      <article v-for="row in rows" :key="row.label" class="admin-metric"><span>{{ row.label }}</span><strong>{{ row.n.toLocaleString('ru-RU') }}</strong><small>{{ rate(row.n, row.d) }} · {{ row.n }} из {{ row.d }}</small></article>
    </div>
    <p class="demo-note">Начало оплаты — доля от созданных; оплата — доля от начавших оплату; открытие — от опубликованных; ответ — от открытых. Тестовые и реальные оплаты могут пересекаться у одной открытки. Оплата дополнительных услуг исключена.</p>
    <div class="conversion-heading">
      <h3>По шаблонам</h3>
      <div class="conversion-controls"><BaseButton icon-only variant="secondary" :disabled="disabled || !sorted.length" aria-label="Скачать CSV конверсии" title="Скачать CSV конверсии" @click="exportCsv"><Download :size="17" aria-hidden="true" /></BaseButton></div>
    </div>
    <p v-if="!sorted.length" class="demo-note">Нет созданных открыток за период.</p>
    <div v-else class="conversion-table-wrap">
      <table class="conversion-table">
        <thead><tr><th scope="col">Шаблон</th><th v-for="item in ([{key:'created',label:'Создано'},{key:'paid',label:'Оплачено'},{key:'opened',label:'Открыто'}] as const)" :key="item.key" scope="col" :aria-sort="sort === item.key ? 'descending' : 'none'"><button type="button" class="conversion-sort" @click="sort = item.key; offset = 0">{{ item.label }} <ArrowUpDown :size="14" aria-hidden="true" /></button></th><th scope="col">Оплата / создано</th><th scope="col">Ответов</th></tr></thead>
        <tbody><tr v-for="row in visible" :key="row.template_id"><th scope="row">{{ row.template_id }}</th><td>{{ row.funnel.created }}</td><td>{{ row.funnel.paid }}</td><td>{{ row.funnel.opened }}</td><td>{{ rate(row.funnel.paid, row.funnel.created) }}</td><td>{{ answered(row.funnel) }}</td></tr></tbody>
      </table>
    </div>
    <BasePagination v-if="sorted.length > 15" :total="sorted.length" :offset="offset" :limit="limit" :disabled="disabled" @change="changePage" />
    <p class="demo-note">Посещаемость, источники и цели анализируются отдельно в <NuxtLink to="/admin/metrica">Яндекс Метрике</NuxtLink>. Воронка от визита до оплаты требует согласованного идентификатора сессии и не рассчитывается из несвязанных агрегатов.</p>
  </section>
</template>
<style scoped>
.conversion-section{min-width:0}.conversion-rates{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,165px),1fr));gap:12px}.conversion-rates .admin-metric{min-width:0}.conversion-heading,.conversion-controls{display:flex;align-items:center;justify-content:space-between;gap:8px}.conversion-table-wrap{overflow-x:auto;min-width:0}.conversion-table{border-collapse:collapse;width:100%;font-size:.875rem;white-space:nowrap}.conversion-table :is(th,td){text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}.conversion-table tbody th{font-weight:500;max-width:220px;white-space:normal;overflow-wrap:anywhere}.conversion-sort{display:inline-flex;align-items:center;gap:5px;font-weight:inherit}.conversion-section a{text-decoration:underline}
</style>
