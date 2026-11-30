<script setup lang="ts">
import { CalendarDays, Clock, ChevronLeft, ChevronRight, X, Check } from '@lucide/vue'

const props = defineProps<{ mode: 'date' | 'time' | 'datetime-local', label: string, modelValue?: string, required?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const id = useId()
const root = useTemplateRef<HTMLElement>('root')
const input = useTemplateRef<HTMLInputElement>('input')
const trigger = useTemplateRef<HTMLButtonElement>('trigger')
const expanded = ref(false)
const months = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']
const weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
const pad = (n: number) => String(n).padStart(2, '0')
const dateKey = (d: Date) => d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate())
function todayKey() { const d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) }
function validDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number(value.slice(0, 4)) < 1900) return false
  const d = new Date(value + 'T00:00:00Z')
  return Number.isFinite(d.valueOf()) && dateKey(d) === value
}
const validTime = (value: string) => /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value)
function format(value: string) {
  if (props.mode === 'time' || !value) return value
  const [date, time] = value.split('T')
  return date!.split('-').reverse().join('.') + (time ? ' ' + time : '')
}
function parse(value: string) {
  const text = value.trim()
  if (!text) return ''
  if (props.mode === 'time') return validTime(text) ? text : null
  const normalized = text.replace(/^(\d{2})\.(\d{2})\.(\d{4})/, '$3-$2-$1').replace(' ', 'T')
  if (props.mode === 'date') return validDate(normalized) ? normalized : null
  const [date, time, extra] = normalized.split('T')
  return date && time && extra === undefined && validDate(date) && validTime(time) ? date + 'T' + time : null
}
const raw = ref(format(props.modelValue ?? ''))
const invalid = ref(false)
const chosenDate = ref('')
const chosenTime = ref('')
const month = ref('')
const focusedDay = ref('')
let lastPublished = props.modelValue ?? ''
function syncParts(value: string) {
  if (props.mode === 'time') chosenTime.value = value
  else {
    const [date, time] = value.split('T')
    chosenDate.value = date ?? ''
    chosenTime.value = time ?? ''
  }
}
syncParts(lastPublished)
watch(() => props.modelValue, value => {
  if ((value ?? '') === lastPublished) return
  lastPublished = value ?? ''
  raw.value = format(lastPublished)
  syncParts(lastPublished)
  invalid.value = false
  input.value?.setCustomValidity('')
})
function publish(value: string) {
  lastPublished = value
  emit('update:modelValue', value)
}
function edit(event: Event) {
  raw.value = (event.target as HTMLInputElement).value
  const value = parse(raw.value)
  invalid.value = value === null
  input.value?.setCustomValidity(invalid.value ? 'Введите корректную дату или время.' : '')
  syncParts(value ?? '')
  publish(value ?? '')
}
function commit() {
  const value = props.mode === 'time' ? chosenTime.value : props.mode === 'date' ? chosenDate.value : chosenDate.value && chosenTime.value ? chosenDate.value + 'T' + chosenTime.value : ''
  raw.value = value ? format(value) : chosenDate.value ? format(chosenDate.value) : chosenTime.value
  invalid.value = !!raw.value && !value
  input.value?.setCustomValidity(invalid.value ? 'Выберите дату и время.' : '')
  publish(value)
}
function close(restore = false) { expanded.value = false; if (restore) trigger.value?.focus() }
function toggle() {
  if (expanded.value) { close(); return }
  const date = validDate(chosenDate.value) ? chosenDate.value : todayKey()
  month.value = date.slice(0, 7) + '-01'
  focusedDay.value = date
  expanded.value = true
}
const monthDate = computed(() => new Date(month.value + 'T00:00:00Z'))
const monthLabel = computed(() => months[monthDate.value.getUTCMonth()] + ' ' + monthDate.value.getUTCFullYear())
const days = computed(() => {
  const start = new Date(monthDate.value)
  start.setUTCDate(1 - (start.getUTCDay() + 6) % 7)
  return Array.from({ length: 42 }, (_, i) => {
    const d = new Date(start); d.setUTCDate(d.getUTCDate() + i)
    const key = dateKey(d)
    return { key, day: d.getUTCDate(), outside: d.getUTCMonth() !== monthDate.value.getUTCMonth(), today: key === todayKey() }
  })
})
function shiftMonth(delta: number) {
  const d = new Date(monthDate.value); d.setUTCMonth(d.getUTCMonth() + delta)
  if (d.getUTCFullYear() < 1900 || d.getUTCFullYear() > 9999) return
  month.value = dateKey(d)
  focusedDay.value = month.value
}
function selectDate(value: string) {
  if (!validDate(value)) return
  chosenDate.value = value
  focusedDay.value = value
  month.value = value.slice(0, 7) + '-01'
  commit()
  if (props.mode === 'date') close(true)
}
function selectHour(hour: number) {
  chosenTime.value = pad(hour) + ':' + (chosenTime.value.slice(3) || '00')
  commit()
}
function selectMinute(minute: number) {
  chosenTime.value = (chosenTime.value.slice(0, 2) || '00') + ':' + pad(minute)
  commit()
}
function clear() { chosenDate.value = ''; chosenTime.value = ''; commit(); close(true) }
function dayKeys(event: KeyboardEvent, key: string) {
  const offsets: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
  if (!(event.key in offsets)) return
  event.preventDefault()
  const d = new Date(key + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + offsets[event.key]!)
  const next = dateKey(d)
  if (!validDate(next)) return
  month.value = next.slice(0, 7) + '-01'
  focusedDay.value = next
  nextTick(() => root.value?.querySelector<HTMLElement>('[data-day="' + next + '"]')?.focus())
}
function outside(event: Event) { if (expanded.value && event.target instanceof Node && !root.value?.contains(event.target)) close() }
onMounted(() => { document.addEventListener('pointerdown', outside); document.addEventListener('focusin', outside) })
onBeforeUnmount(() => { document.removeEventListener('pointerdown', outside); document.removeEventListener('focusin', outside) })
</script>

<template>
  <div ref="root" class="temporal-field" @keydown.esc.stop.prevent="close(true)">
    <label :for="id" class="field-label">{{ label }}</label>
    <div class="temporal-input-wrap">
      <input :id="id" ref="input" class="ui-input temporal-input" type="text" :value="raw" :required="required" :aria-invalid="invalid" :placeholder="mode === 'date' ? 'дд.мм.гггг' : mode === 'time' ? 'чч:мм' : 'дд.мм.гггг чч:мм'" autocomplete="off" :maxlength="mode === 'datetime-local' ? 16 : mode === 'date' ? 10 : 5" @input="edit" @blur="!invalid && (raw = format(modelValue ?? ''))" @keydown.alt.down.prevent="toggle">
      <button v-if="raw" type="button" class="temporal-icon temporal-clear" :aria-label="'Очистить: ' + label" @click="clear"><X :size="17" aria-hidden="true"/></button>
      <button ref="trigger" type="button" class="temporal-icon temporal-trigger" :aria-label="'Выбрать: ' + label" :aria-expanded="expanded" :aria-controls="id + '-panel'" @click="toggle"><Clock v-if="mode === 'time'" :size="20" :stroke-width="1.8" aria-hidden="true"/><CalendarDays v-else :size="20" :stroke-width="1.8" aria-hidden="true"/></button>
    </div>
    <div v-if="expanded" :id="id + '-panel'" class="temporal-panel" role="group" :aria-label="'Выбор: ' + label">
      <template v-if="mode !== 'time'">
        <div class="temporal-month">
          <button type="button" aria-label="Предыдущий месяц" @click="shiftMonth(-1)"><ChevronLeft :size="20" aria-hidden="true"/></button>
          <strong aria-live="polite">{{ monthLabel }}</strong>
          <button type="button" aria-label="Следующий месяц" @click="shiftMonth(1)"><ChevronRight :size="20" aria-hidden="true"/></button>
        </div>
        <div class="temporal-calendar">
          <span v-for="day in weekdays" :key="day" class="temporal-weekday">{{ day }}</span>
          <button v-for="day in days" :key="day.key" type="button" :data-day="day.key" :data-outside="day.outside" :data-today="day.today" :aria-label="format(day.key)" :aria-pressed="chosenDate === day.key" :tabindex="focusedDay === day.key ? 0 : -1" @click="selectDate(day.key)" @keydown="dayKeys($event, day.key)">{{ day.day }}</button>
        </div>
        <button type="button" class="temporal-today" @click="selectDate(todayKey())">Сегодня</button>
      </template>
      <template v-if="mode !== 'date'">
        <div class="temporal-time-heading"><span>Часы</span><strong>{{ chosenTime || '—:—' }}</strong><span>Минуты</span></div>
        <div class="temporal-time-options">
          <div class="temporal-hours" role="group" aria-label="Часы">
            <button v-for="hour in 24" :key="hour" type="button" :aria-label="pad(hour - 1) + ' ч'" :aria-pressed="chosenTime.slice(0, 2) === pad(hour - 1)" @click="selectHour(hour - 1)">{{ pad(hour - 1) }}</button>
          </div>
          <div class="temporal-minutes" role="group" aria-label="Минуты">
            <button v-for="minute in 12" :key="minute" type="button" :aria-label="pad((minute - 1) * 5) + ' мин'" :aria-pressed="chosenTime.slice(3) === pad((minute - 1) * 5)" @click="selectMinute((minute - 1) * 5)">{{ pad((minute - 1) * 5) }}</button>
          </div>
        </div>
        <p class="temporal-note">Любые минуты можно указать в поле вручную.</p>
        <button type="button" class="temporal-done" :disabled="!chosenTime || (mode === 'datetime-local' && !chosenDate)" @click="close(true)"><Check :size="16" aria-hidden="true"/> Готово</button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.temporal-field{display:grid;gap:7px;min-width:0;width:100%;text-align:left;color:var(--ink)}
.temporal-input-wrap{position:relative;display:flex;align-items:center;min-width:0}
.temporal-input{padding-inline-end:76px;min-width:0;text-align:left}
.temporal-input[aria-invalid=true]{border-color:var(--brand-primary)}
.temporal-icon{position:absolute;display:grid;place-items:center;width:34px;height:34px;border-radius:10px;color:var(--brand-primary);transition:background-color .26s ease}
.temporal-icon:hover{background:var(--occasion-soft,#f0e9ed)}
.temporal-trigger{right:7px}.temporal-clear{right:42px;color:var(--muted)}
.temporal-panel{display:grid;gap:10px;padding:12px;border:1px solid var(--line);border-radius:16px;background:var(--surface,#fff);box-shadow:0 8px 24px #30252a0b;min-width:0}
.temporal-month{display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:.95rem}
.temporal-month button{width:34px;height:34px;display:grid;place-items:center;border-radius:10px;color:var(--brand-primary)}
.temporal-calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;text-align:center}
.temporal-weekday{font-size:.75rem;color:var(--muted);padding:4px 0}
.temporal-calendar button,.temporal-time-options button{border:1px solid transparent;border-radius:10px;min-width:0;min-height:34px;font-size:.83rem;transition:background-color .26s ease,border-color .26s ease,color .26s ease;font-variant-numeric:tabular-nums}
.temporal-calendar button[data-outside=true]{color:var(--muted);opacity:.55}
.temporal-calendar button[data-today=true]{border-color:var(--line);font-weight:750}
.temporal-calendar button[aria-pressed=true],.temporal-time-options button[aria-pressed=true]{background:var(--brand-primary);color:white;opacity:1}
.temporal-calendar button:hover:not([aria-pressed=true]),.temporal-time-options button:hover:not([aria-pressed=true]),.temporal-month button:hover{background:var(--occasion-soft,#f0e9ed)}
.temporal-today,.temporal-done{display:flex;align-items:center;justify-content:center;gap:6px;min-height:38px;border-radius:12px;color:var(--brand-primary);background:var(--occasion-soft,#f0e9ed);font-size:.85rem;font-weight:700}
.temporal-done{background:var(--brand-primary);color:white}
.temporal-time-heading{display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:.78rem;color:var(--muted)}
.temporal-time-heading strong{font-size:1.15rem;color:var(--brand-primary);font-variant-numeric:tabular-nums}
.temporal-time-options{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.temporal-hours,.temporal-minutes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3px;align-content:start}
.temporal-note{font-size:.72rem;color:var(--muted);margin:0}
@media(max-width:400px){.temporal-panel{padding:8px}.temporal-calendar button,.temporal-time-options button{min-height:31px;font-size:.76rem}.temporal-calendar{gap:2px}}
</style>