<script setup lang="ts">
import { ChevronRight } from '@lucide/vue'
interface Series { label: string, values: number[], tone: 'primary' | 'secondary' | 'tertiary' }
const props = defineProps<{ title: string, dates: string[], series: readonly Series[], unit: 'rub' | 'xtr' | 'count' }>()
const active = ref<number | null>(null)
const format = (value: number) => new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 }).format(value) + (props.unit === 'rub' ? ' ₽' : props.unit === 'xtr' ? ' XTR' : '')
const maxValue = computed(() => Math.max(0, ...props.series.flatMap(item => item.values)))
const top = computed(() => {
  const raw = maxValue.value / 4
  if (!raw) return 4
  const magnitude = 10 ** Math.floor(Math.log10(raw))
  const step = ([1, 2, 2.5, 5, 10].find(value => value >= raw / magnitude) ?? 10) * magnitude
  return Math.max(props.unit === 'count' || props.unit === 'xtr' ? 4 : .04, Math.ceil(step * 4))
})
const ticks = computed(() => [1, .75, .5, .25, 0].map(value => value * top.value))
const labelIndices = computed(() => [...new Set([0, Math.round((props.dates.length - 1) / 2), props.dates.length - 1])].filter(index => index >= 0 && index < props.dates.length))
function dateLabel(date: string) { return date.slice(8, 10) + '.' + date.slice(5, 7) }
function fullDateLabel(date: string) { return date.slice(8, 10) + '.' + date.slice(5, 7) + '.' + date.slice(0, 4) }
function description(index: number) {
  return fullDateLabel(props.dates[index]!) + ': ' + props.series.map(item => item.label + ' — ' + format(item.values[index] ?? 0)).join('; ')
}
watch(() => props.dates, () => { active.value = null })
</script>

<template>
  <section class="analytics-figure" :aria-label="title">
    <h3>{{ title }}</h3>
    <div class="chart-legend">
      <span v-for="item in series" :key="item.label"><i :data-tone="item.tone" />{{ item.label }}</span>
    </div>
    <template v-if="dates.length">
      <div class="chart-layout">
        <div class="chart-axis" aria-hidden="true"><span v-for="tick in ticks" :key="tick">{{ format(tick) }}</span></div>
        <div class="chart-area">
          <div class="chart-grid" aria-hidden="true"><i v-for="tick in ticks" :key="tick" /></div>
          <div class="chart-bars" :class="{ 'chart-bars--dense': dates.length > 30 }" role="img" :aria-label="title + '. ' + (maxValue ? 'Данные по дням доступны в таблице ниже.' : 'За период нет операций.')">
            <div v-for="(date, index) in dates" :key="date" class="chart-day" :class="{ 'chart-day--active': active === index }" :title="description(index)" @pointerenter="active = index" @pointerleave="active = null">
              <span v-for="item in series" :key="item.label" class="chart-bar" :data-tone="item.tone" :style="{ height: (item.values[index] ?? 0) / top * 100 + '%' }" />
            </div>
          </div>
          <p v-if="!maxValue" class="chart-zero">Нет операций за период · 0</p>
        </div>
        <div class="chart-dates"><span v-for="index in labelIndices" :key="index">{{ dateLabel(dates[index]!) }}</span></div>
      </div>
      <p class="chart-detail" aria-live="off">{{ active === null ? 'Наведите на день или откройте таблицу.' : description(active) }}</p>
      <details class="chart-table">
        <summary class="ui-disclosure-summary"><ChevronRight class="ui-disclosure-icon" :size="16" aria-hidden="true" /><span>Данные по дням</span></summary>
        <div class="chart-table-scroll"><table><thead><tr><th scope="col">Дата (UTC)</th><th v-for="item in series" :key="item.label" scope="col">{{ item.label }}</th></tr></thead><tbody><tr v-for="(date, index) in dates" :key="date"><th scope="row">{{ dateLabel(date) }}</th><td v-for="item in series" :key="item.label">{{ format(item.values[index] ?? 0) }}</td></tr></tbody></table></div>
      </details>
    </template>
    <p v-else class="chart-empty">Нет данных за выбранный период.</p>
  </section>
</template>

<style scoped>
.analytics-figure{display:grid;align-content:start;gap:12px;min-width:0;padding:16px;border:1px solid var(--line);border-radius:var(--ui-control-radius)}
.analytics-figure h3{font-weight:750}
.chart-legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:.8rem;color:var(--muted)}
.chart-legend span{display:inline-flex;align-items:center;gap:6px}
.chart-legend i{width:10px;height:10px;border-radius:3px;flex:none}
[data-tone=primary]{background:var(--brand-primary)}
[data-tone=secondary]{background:#557d9c}
[data-tone=tertiary]{background:#8c8464}
.chart-layout{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:260px auto;gap:8px;min-width:0}
.chart-axis{display:flex;flex-direction:column;justify-content:space-between;font-size:.7rem;font-variant-numeric:tabular-nums;color:var(--muted);text-align:right}
.chart-area{position:relative;min-width:0}
.chart-grid{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:space-between;pointer-events:none}
.chart-grid i{border-top:1px solid var(--line)}.chart-grid i:last-child{border-color:var(--muted)}
.chart-bars{position:absolute;inset:0;display:flex;align-items:stretch;gap:0}
.chart-day{flex:1 1 0;min-width:0;display:flex;align-items:flex-end;justify-content:center;gap:0;min-height:0}
.chart-bars--dense .chart-bar{border-radius:0}.chart-day--active{background:color-mix(in srgb,var(--brand-primary) 7%,transparent)}
.chart-bar{display:block;flex:1 1 0;min-width:0;max-width:26px;border-radius:3px 3px 0 0}
.chart-zero{position:absolute;inset:0;display:grid;place-items:center;pointer-events:none;color:var(--muted);font-size:.8rem;text-align:center;padding:8px}
.chart-dates{grid-column:2;display:flex;justify-content:space-between;color:var(--muted);font-size:.72rem;font-variant-numeric:tabular-nums}
.chart-detail{min-height:2.6em;font-size:.76rem;color:var(--muted);overflow-wrap:anywhere}
.chart-table{font-size:.8rem}
.chart-table summary{cursor:pointer;color:var(--brand-ink,var(--brand-primary));font-weight:650}
.chart-table-scroll{overflow:auto;max-height:240px;margin-top:8px}
.chart-table table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;text-align:right}
.chart-table th,.chart-table td{padding:6px;border-bottom:1px solid var(--line);font-weight:400}
.chart-table th:first-child{text-align:left}
.chart-empty{min-height:260px;display:grid;place-items:center;color:var(--muted);text-align:center}
@media(max-width:480px){.analytics-figure{padding:12px}.chart-layout{grid-template-rows:200px auto}.chart-day{gap:0;padding-inline:0}}
</style>
