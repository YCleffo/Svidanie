<script setup lang="ts">
import { CalendarDays, Clock, ChevronLeft, ChevronRight, X, Check } from '@lucide/vue'
import BaseTimeWheel from './BaseTimeWheel.vue'

const props = defineProps<{ mode: 'date' | 'time' | 'datetime-local', label: string, modelValue?: string, required?: boolean, relatedDate?: string, preserveExisting?: boolean, hideLabel?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const id = useId()
const root = useTemplateRef<HTMLElement>('root')
const input = useTemplateRef<HTMLInputElement>('input')
const trigger = useTemplateRef<HTMLButtonElement>('trigger')
const expanded = ref(false)
const panel = useTemplateRef<HTMLElement>('panel')
const floating = ref(false)

// The native top layer escapes sticky/overflow containers while preserving
// the component's DOM ancestry, theme, focus handling and native scrolling.
watch(expanded, async (open, _, onCleanup) => {
  if (!open || !floating.value) return
  let cancelled = false
  let frame = 0
  const viewport = window.visualViewport
  const schedule = () => {
    if (!frame) frame = requestAnimationFrame(position)
  }
  function position() {
    frame = 0
    const popup = panel.value
    const anchor = input.value
    if (cancelled || !popup || !anchor || !popup.matches(':popover-open')) return
    const rect = anchor.getBoundingClientRect()
    const scale = anchor.offsetWidth > 0 ? rect.width / anchor.offsetWidth : 1
    popup.style.zoom = scale === 1 ? '' : String(1 / scale)
    const margin = 8
    const gap = 6
    const top = viewport?.offsetTop ?? 0
    const left = viewport?.offsetLeft ?? 0
    const bottom = top + (viewport?.height ?? window.innerHeight)
    const right = left + (viewport?.width ?? document.documentElement.clientWidth)
    if (rect.bottom <= top || rect.top >= bottom || rect.right <= left || rect.left >= right) { close(); return }
    const width = Math.min(rect.width, right - left - 2 * margin)
    popup.style.width = Math.max(0, width) + 'px'
    const below = Math.max(0, bottom - margin - rect.bottom - gap)
    const above = Math.max(0, rect.top - top - margin - gap)
    const desired = popup.scrollHeight + popup.offsetHeight - popup.clientHeight
    const up = below < desired && above > below
    popup.style.maxHeight = Math.max(0, up ? above : below) + 'px'
    popup.style.left = Math.max(left + margin, Math.min(rect.left, right - margin - width)) + 'px'
    popup.style.top = (up ? rect.top - gap - popup.offsetHeight : rect.bottom + gap) + 'px'
  }
  const onScroll = (event: Event) => {
    if (event.target instanceof Node && panel.value?.contains(event.target)) return
    schedule()
  }
  onCleanup(() => {
    cancelled = true
    cancelAnimationFrame(frame)
  })
  await nextTick()
  if (cancelled || !panel.value || !input.value) return
  panel.value.showPopover()
  position()
  if (cancelled) return
  const observer = new ResizeObserver(schedule)
  onCleanup(() => {
    observer.disconnect()
    window.removeEventListener('scroll', onScroll, true)
    window.removeEventListener('resize', schedule)
    viewport?.removeEventListener('resize', schedule)
    viewport?.removeEventListener('scroll', schedule)
  })
  observer.observe(input.value)
  window.addEventListener('scroll', onScroll, { capture: true, passive: true })
  window.addEventListener('resize', schedule, { passive: true })
  viewport?.addEventListener('resize', schedule, { passive: true })
  viewport?.addEventListener('scroll', schedule, { passive: true })
}, { flush: 'post' })

const months = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']
const weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
const pad = (n: number) => String(n).padStart(2, '0')
const dateKey = (d: Date) => d.getUTCFullYear() + '-' + pad(d.getUTCMonth() + 1) + '-' + pad(d.getUTCDate())
const now = ref(0)
let ticker: ReturnType<typeof setInterval> | undefined
function refreshNow() { now.value = Math.floor(Date.now() / 60000) * 60000 }
function todayKey() { const d = new Date(now.value || Date.now()); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) }
function dateAllowed(value: string) { return validDate(value) && value >= todayKey() }
function timeAllowed(date: string, time: string) {
  if (!validTime(time)) return false
  if (!date) return true
  if (!dateAllowed(date)) return false
  const combined = date + 'T' + time
  const d = new Date(combined)
  const actual = d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes())
  return actual === combined && d.valueOf() > (now.value || Date.now())
}
const original = props.modelValue ?? ''
function allowed(value: string, existing = false) {
  if (!value) return true
  if (existing && props.preserveExisting && value === original) return true
  if (props.mode === 'date') return dateAllowed(value)
  if (props.mode === 'time') return timeAllowed(props.relatedDate ?? '', value)
  const [date, time] = value.split('T')
  return !!date && !!time && timeAllowed(date, time)
}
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
const editing = ref(false)
const visibleInvalid = computed(() => invalid.value && (!editing.value || raw.value.length >= (props.mode === 'date' ? 10 : props.mode === 'time' ? 5 : 16)))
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
function mask(value: string) {
  const digits = value.replace(/\D/g, '').slice(0, props.mode === 'time' ? 4 : props.mode === 'date' ? 8 : 12)
  const groups = props.mode === 'time' ? [2, 2] : props.mode === 'date' ? [2, 2, 4] : [2, 2, 4, 2, 2]
  const separators = props.mode === 'time' ? [':'] : ['.', '.', ' ', ':']
  let result = '', offset = 0
  for (const [index, length] of groups.entries()) {
    const part = digits.slice(offset, offset + length)
    if (!part) break
    result += (index ? separators[index - 1] : '') + part
    offset += length
  }
  return result
}
function edit(event: Event) {
  const field = event.target as HTMLInputElement
  const entered = field.value
  const position = field.selectionStart ?? entered.length
  let digitPosition = entered.slice(0, position).replace(/\D/g, '').length
  let digits = entered.replace(/\D/g, '')
  const inputType = (event as InputEvent).inputType
  if (digits === raw.value.replace(/\D/g, '') && entered.length < raw.value.length) {
    if (inputType === 'deleteContentBackward' && digitPosition > 0) {
      digits = digits.slice(0, digitPosition - 1) + digits.slice(digitPosition)
      digitPosition--
    } else if (inputType === 'deleteContentForward') {
      digits = digits.slice(0, digitPosition) + digits.slice(digitPosition + 1)
    }
  }
  const iso = props.mode !== 'time' && /^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?$/.test(entered)
  raw.value = iso ? format(entered.replace(' ', 'T')) : mask(digits)
  if (field.value !== raw.value) {
    field.value = raw.value
    let caret = 0, count = 0
    while (caret < raw.value.length && count < digitPosition) {
      if (/\d/.test(raw.value[caret]!)) count++
      caret++
    }
    if (iso) caret = raw.value.length
    field.setSelectionRange(caret, caret)
  }
  const value = parse(raw.value)
  refreshNow()
  invalid.value = value === null || !allowed(value)
  input.value?.setCustomValidity(invalid.value ? 'Введите корректную дату или время.' : '')
  syncParts(value ?? '')
  publish(invalid.value ? '' : value ?? '')
}
function commit() {
  const value = props.mode === 'time' ? chosenTime.value : props.mode === 'date' ? chosenDate.value : chosenDate.value && chosenTime.value ? chosenDate.value + 'T' + chosenTime.value : ''
  raw.value = value ? format(value) : chosenDate.value ? format(chosenDate.value) : chosenTime.value
  refreshNow()
  invalid.value = !!raw.value && (!value || !allowed(value))
  input.value?.setCustomValidity(invalid.value ? 'Выберите дату и время.' : '')
  publish(invalid.value ? '' : value)
}
function close(restore = false) {
  if (floating.value && panel.value?.matches(':popover-open')) panel.value.hidePopover()
  expanded.value = false
  if (restore) trigger.value?.focus({ preventScroll: true })
}
function toggle() {
  if (expanded.value) { close(); return }
  refreshNow()
  const date = dateAllowed(chosenDate.value) ? chosenDate.value : todayKey()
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
    return { key, day: d.getUTCDate(), outside: d.getUTCMonth() !== monthDate.value.getUTCMonth(), today: key === todayKey(), disabled: !dateAllowed(key) }
  })
})
function shiftMonth(delta: number) {
  const d = new Date(monthDate.value); d.setUTCMonth(d.getUTCMonth() + delta)
  if (d.getUTCFullYear() < 1900 || d.getUTCFullYear() > 9999) return
  if (dateKey(d).slice(0, 7) < todayKey().slice(0, 7)) return
  month.value = dateKey(d)
  focusedDay.value = month.value < todayKey() ? todayKey() : month.value
}
function selectDate(value: string) {
  refreshNow()
  if (!dateAllowed(value)) return
  chosenDate.value = value
  if (props.mode === 'datetime-local' && chosenTime.value && (invalid.value || !timeAllowed(value, chosenTime.value))) chosenTime.value = ''
  focusedDay.value = value
  month.value = value.slice(0, 7) + '-01'
  commit()
  if (props.mode === 'date') close(true)
}
const timeDate = computed(() => props.mode === 'datetime-local' ? chosenDate.value : props.relatedDate ?? '')
const available = computed(() => Array.from({ length: 24 }, (_, hour) => Array.from({ length: 60 }, (_, minute) => minute).filter(minute => timeAllowed(timeDate.value, pad(hour) + ':' + pad(minute)))))
const hours = computed(() => available.value.flatMap((minutes, hour) => minutes.length ? [hour] : []))
const wheelHour = computed(() => hours.value.includes(Number(chosenTime.value.slice(0, 2))) && chosenTime.value ? Number(chosenTime.value.slice(0, 2)) : hours.value[0] ?? -1)
const minutes = computed(() => available.value[wheelHour.value] ?? [])
const wheelMinute = computed(() => chosenTime.value && minutes.value.includes(Number(chosenTime.value.slice(3))) ? Number(chosenTime.value.slice(3)) : minutes.value[0] ?? -1)
function selectHour(hour: number) {
  refreshNow()
  const options = available.value[hour] ?? []
  if (!options.length) return
  const old = Number(chosenTime.value.slice(3))
  chosenTime.value = pad(hour) + ':' + pad(options.includes(old) ? old : options[0]!)
  commit()
}
function selectMinute(minute: number) {
  refreshNow()
  if (!minutes.value.includes(minute)) return
  chosenTime.value = pad(wheelHour.value) + ':' + pad(minute)
  commit()
}
function finishTime() {
  if (wheelHour.value < 0 || wheelMinute.value < 0) return
  selectMinute(wheelMinute.value)
  if (!invalid.value) close(true)
}
function revalidate() {
  const value = parse(raw.value)
  if (!value || invalid.value && !lastPublished) return
  if (!allowed(value, true)) {
    invalid.value = true
    input.value?.setCustomValidity('Выберите дату и время в будущем.')
    publish('')
  }
}
watch(now, revalidate)
watch(() => props.relatedDate, () => {
  refreshNow()
  if (chosenTime.value && !timeAllowed(props.relatedDate ?? '', chosenTime.value)) {
    chosenTime.value = ''
    raw.value = ''
    invalid.value = false
    input.value?.setCustomValidity('')
    publish('')
  } else revalidate()
})
function clear() { chosenDate.value = ''; chosenTime.value = ''; commit(); close(true) }
function dayKeys(event: KeyboardEvent, key: string) {
  const offsets: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
  if (!(event.key in offsets)) return
  event.preventDefault()
  const d = new Date(key + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + offsets[event.key]!)
  const next = dateKey(d)
  if (!dateAllowed(next)) return
  month.value = next.slice(0, 7) + '-01'
  focusedDay.value = next
  nextTick(() => root.value?.querySelector<HTMLElement>('[data-day="' + next + '"]')?.focus())
}
function outside(event: Event) { if (expanded.value && event.target instanceof Node && !root.value?.contains(event.target)) close() }
onMounted(() => { floating.value = typeof HTMLElement.prototype.showPopover === 'function'; refreshNow(); ticker = setInterval(refreshNow, 1000); revalidate(); document.addEventListener('pointerdown', outside); document.addEventListener('focusin', outside) })
onBeforeUnmount(() => { if (ticker) clearInterval(ticker); document.removeEventListener('pointerdown', outside); document.removeEventListener('focusin', outside) })
</script>

<template>
  <div ref="root" class="temporal-field" @keydown.esc.stop.prevent="close(true)">
    <label :for="id" class="field-label" :class="{ 'sr-only': hideLabel }">{{ label }}</label>
    <div class="temporal-input-wrap">
      <input :id="id" ref="input" class="ui-input temporal-input" type="text" inputmode="numeric" :value="raw" :required="required" :aria-invalid="visibleInvalid" :placeholder="mode === 'date' ? 'дд.мм.гггг' : mode === 'time' ? 'чч:мм' : 'дд.мм.гггг чч:мм'" autocomplete="off" @input="edit" @focus="editing = true" @blur="editing = false; !invalid && (raw = format(modelValue ?? ''))" @keydown.alt.down.prevent="toggle">
      <button v-if="raw" type="button" class="temporal-icon temporal-clear" :aria-label="'Очистить: ' + label" @click="clear"><X :size="17" aria-hidden="true"/></button>
      <button ref="trigger" type="button" class="temporal-icon temporal-trigger" :aria-label="'Выбрать: ' + label" :aria-expanded="expanded" :aria-controls="id + '-panel'" @click="toggle"><Clock v-if="mode === 'time'" :size="20" :stroke-width="1.8" aria-hidden="true"/><CalendarDays v-else :size="20" :stroke-width="1.8" aria-hidden="true"/></button>

    </div>
    <p v-if="visibleInvalid" class="temporal-note" role="alert">Введите корректную дату и время в будущем.</p>

    <div v-if="expanded" :id="id + '-panel'" ref="panel" :popover="floating ? 'manual' : undefined" class="temporal-panel" role="group" :aria-label="'Выбор: ' + label">
      <template v-if="mode !== 'time'">
        <div class="temporal-month">
          <button type="button" aria-label="Предыдущий месяц" :disabled="month.slice(0, 7) <= todayKey().slice(0, 7)" @click="shiftMonth(-1)"><ChevronLeft :size="20" aria-hidden="true"/></button>
          <strong aria-live="polite">{{ monthLabel }}</strong>
          <button type="button" aria-label="Следующий месяц" @click="shiftMonth(1)"><ChevronRight :size="20" aria-hidden="true"/></button>
        </div>
        <div class="temporal-calendar">
          <span v-for="day in weekdays" :key="day" class="temporal-weekday">{{ day }}</span>
          <button v-for="day in days" :key="day.key" type="button" :data-day="day.key" :data-outside="day.outside" :data-today="day.today" :disabled="day.disabled" :aria-label="format(day.key)" :aria-pressed="chosenDate === day.key" :tabindex="focusedDay === day.key ? 0 : -1" @click="selectDate(day.key)" @keydown="dayKeys($event, day.key)">{{ day.day }}</button>
        </div>
        <button type="button" class="temporal-today" @click="selectDate(todayKey())">Сегодня</button>
      </template>
      <template v-if="mode !== 'date'">
        <div class="temporal-time-heading"><span>Часы</span><strong>{{ wheelHour < 0 ? '—:—' : pad(wheelHour) + ':' + pad(wheelMinute) }}</strong><span>Минуты</span></div>
        <div v-if="hours.length" class="temporal-time-options">
          <BaseTimeWheel class="temporal-hours" label="Часы" suffix="ч" :values="hours" :value="wheelHour" @select="selectHour" />
          <BaseTimeWheel class="temporal-minutes" label="Минуты" suffix="мин" :values="minutes" :value="wheelMinute" @select="selectMinute" />
        </div>
        <p v-else class="temporal-note">На эту дату больше нет доступного времени. Выберите другой день.</p>
        <button type="button" class="temporal-done" :disabled="!hours.length || (mode === 'datetime-local' && !chosenDate)" @click="finishTime"><Check :size="16" aria-hidden="true"/> Готово</button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.temporal-field{display:grid;gap:7px;min-width:0;width:100%;text-align:left;color:var(--ink)}
.temporal-input-wrap{position:relative;display:flex;align-items:center;min-width:0}
.temporal-input{padding-inline-end:calc(2 * var(--ui-target-size) + 10px);min-width:0;text-align:left}
.temporal-input[aria-invalid=true]{border-color:var(--ui-error)}
.temporal-icon{position:absolute;display:grid;place-items:center;width:var(--ui-target-size);height:var(--ui-target-size);border-radius:var(--ui-control-radius);color:var(--brand-primary);transition:background-color var(--ui-motion-fast) ease}
.temporal-icon:hover{background:var(--occasion-soft,#f0e9ed)}
.temporal-trigger{inset-inline-end:3px}.temporal-clear{inset-inline-end:calc(var(--ui-target-size) + 4px);color:var(--muted)}
.temporal-panel{display:grid;gap:10px;padding:12px;border:1px solid var(--line);border-radius:16px;background:var(--surface,#fff);box-shadow:0 8px 24px #30252a0b;min-width:0}
.temporal-panel[popover]{position:fixed;inset:auto;margin:0;box-sizing:border-box;max-width:none;overflow-y:auto;overflow-x:hidden;overscroll-behavior-y:contain;color:var(--ink);box-shadow:none}
.temporal-panel[popover]:not(:popover-open){display:none}
.temporal-panel[popover]:popover-open{display:grid}
.temporal-month{display:flex;align-items:center;justify-content:space-between;gap:6px;font-size:.95rem}
.temporal-month button{width:var(--ui-target-size);height:var(--ui-target-size);display:grid;place-items:center;border-radius:10px;color:var(--brand-primary)}
.temporal-calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;text-align:center}
.temporal-weekday{font-size:.75rem;color:var(--muted);padding:4px 0}
.temporal-calendar button,.temporal-time-options button{border:1px solid transparent;border-radius:10px;min-width:0;min-height:34px;font-size:.83rem;transition:background-color .26s ease,border-color .26s ease,color .26s ease;font-variant-numeric:tabular-nums}
.temporal-calendar button[data-outside=true]{color:var(--muted);opacity:.55}
.temporal-calendar button[data-today=true]{border-color:var(--line);font-weight:750}
.temporal-calendar button[aria-pressed=true],.temporal-time-options button[aria-pressed=true]{background:var(--brand-primary);color:white;opacity:1}
.temporal-calendar button:hover:not([aria-pressed=true]),.temporal-time-options button:hover:not([aria-pressed=true]),.temporal-month button:hover{background:var(--occasion-soft,#f0e9ed)}
.temporal-today,.temporal-done{display:flex;align-items:center;justify-content:center;gap:6px;min-height:var(--ui-target-size);border-radius:var(--ui-control-radius);color:var(--brand-primary);background:var(--occasion-soft,#f0e9ed);font-size:.85rem;font-weight:700}
.temporal-done{background:var(--brand-primary);color:white}
.temporal-time-heading{display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:.78rem;color:var(--muted)}
.temporal-time-heading strong{font-size:1.15rem;color:var(--brand-primary);font-variant-numeric:tabular-nums}
.temporal-time-options{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.temporal-calendar button:disabled,.temporal-month button:disabled{opacity:.28;cursor:not-allowed;pointer-events:none}
.temporal-note{font-size:.72rem;color:var(--muted);margin:0}
@media(max-width:400px){.temporal-panel{padding:8px}.temporal-calendar button,.temporal-time-options button{min-height:31px;font-size:.76rem}.temporal-calendar{gap:2px}}
</style>
