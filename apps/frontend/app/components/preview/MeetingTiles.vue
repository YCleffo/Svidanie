<script setup lang="ts">
import { Check } from '@lucide/vue'
import { meetingOptions, type OptionField } from '#shared/utils/recipient-flow'
const props = defineProps<{ field: OptionField, options?: string[], modelValue?: string, legacy?: boolean, label?: string, placeholder?: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const placeIdeas = ['Кафе', 'Ресторан', 'Парк', 'Кинотеатр', 'Дома']
const choices = computed(() => {
  const values = (props.options ?? (props.legacy ? [] : meetingOptions[props.field])).map(item => item.trim()).filter(Boolean)
  return [...new Set(props.field === 'place' && !values.length ? placeIdeas : values)]
})
const multiple = computed(() => props.field !== 'place')
const selected = computed(() => {
  const value = props.modelValue?.trim() ?? ''
  return !value ? [] : multiple.value && !choices.value.includes(value) ? value.split(';').map(item => item.trim()).filter(Boolean) : [value]
})
const limit = 120
const limitReached = ref(false)
function toggle(choice: string) {
  limitReached.value = false
  if (!multiple.value) { emit('update:modelValue', choice); return }
  const values = selected.value.includes(choice) ? selected.value.filter(item => item !== choice) : [...selected.value, choice]
  const next = values.join('; ')
  if (next.length > limit) { limitReached.value = true; return }
  emit('update:modelValue', next)
}
function editAnswer(value: string) {
  limitReached.value = false
  emit('update:modelValue', value)
}
const illustrations: Record<OptionField, string> = { food: '🍽️', drinks: '🥤', place: '📍', activity: '🎯' }
const pictograms: [RegExp, string][] = [
  [/пицц/i, '🍕'], [/бургер/i, '🍔'], [/ролл|суши/i, '🍣'], [/паст/i, '🍝'], [/стейк|шашлык/i, '🥩'], [/рыб/i, '🐟'], [/салат|поке/i, '🥗'], [/рамен|суп/i, '🍜'], [/тако/i, '🌮'], [/пельмен|вареник/i, '🥟'], [/мясо/i, '🍖'], [/десерт|торт/i, '🍰'], [/морожен/i, '🍨'], [/блин/i, '🥞'], [/выпеч/i, '🥐'], [/завтрак/i, '🍳'],
  [/кофе/i, '☕'], [/чай/i, '🍵'], [/лимонад/i, '🍋'], [/сок/i, '🧃'], [/коктейл/i, '🍹'], [/вино/i, '🍷'], [/вода/i, '💧'], [/матч/i, '🍵'], [/какао/i, '☕'], [/смузи/i, '🥤'], [/молоч/i, '🥛'], [/компот/i, '🧃'],
  [/кино/i, '🎬'], [/боулинг/i, '🎳'], [/бильярд/i, '🎱'], [/каток/i, '⛸️'], [/мастер-класс/i, '🎨'], [/аттракцион/i, '🎡'], [/ужин/i, '🍽️'], [/велосип/i, '🚲'], [/прогул/i, '🚶'], [/парк/i, '🌳'], [/караоке/i, '🎤'], [/квест/i, '🔐'], [/музе|выстав/i, '🖼️'], [/театр/i, '🎭'], [/концерт/i, '🎵'], [/игр/i, '🎲'], [/фото/i, '📸'], [/спорт/i, '🏃'], [/ресторан|кафе/i, '🍽️'], [/дом/i, '🏡'], [/пикник/i, '🧺'],
]
function picture(value: string) { return pictograms.find(([pattern]) => pattern.test(value))?.[1] ?? illustrations[props.field] }
const id = useId()
</script>

<template>
  <div class="meeting-tiles" role="group" :aria-label="'Выбор: ' + (label || 'Место')">
    <p v-if="multiple && choices.length" class="demo-note">Можно выбрать несколько вариантов.</p>
    <div v-if="choices.length" class="meeting-tiles-grid">
      <button v-for="choice in choices" :key="choice" type="button" class="meeting-tile" :aria-pressed="selected.includes(choice)" @click="toggle(choice)">
        <span class="meeting-tile-picture" aria-hidden="true">
          <svg v-if="/хачапури/i.test(choice)" class="food-illustration" viewBox="0 0 64 64" fill="none">
            <path d="M3 32C11 24 15 13 32 13s21 11 29 19c-8 8-12 19-29 19S11 40 3 32Z" fill="#b86d34"/>
            <path d="M7 30C15 24 18 15 32 15s17 9 25 15c-8 9-12 17-25 17S15 39 7 30Z" fill="#efb766"/>
            <path d="M14 30c6-7 11-11 18-11s12 4 18 11c-6 7-10 13-18 13s-12-6-18-13Z" fill="#ffe2a0"/>
            <path d="M22 30c0-6 7-9 13-6 5-2 10 5 7 10s-8 6-14 3c-6 0-8-4-6-7Z" fill="#fff5da"/>
            <circle cx="33" cy="31" r="7" fill="#f3a12d"/><circle cx="31" cy="29" r="2" fill="#ffd46a"/>
            <path d="M12 32c3 3 5 6 8 7m31-7c-3 3-5 6-8 7" stroke="#d18a42" stroke-width="2" stroke-linecap="round"/>
          </svg>
          <template v-else>{{ picture(choice) }}</template>
          <Check v-if="selected.includes(choice)" class="meeting-tile-check" :size="18" />
        </span>
        <span>{{ choice }}</span>
      </button>
    </div>
    <template v-if="field !== 'place'">
      <label :for="id" class="field-label">{{ label }}</label>
      <input :id="id" class="ui-input" :value="modelValue ?? ''" :placeholder="placeholder || 'Свой вариант'" :maxlength="limit" @input="editAnswer(($event.target as HTMLInputElement).value)">
      <p v-if="limitReached" role="status" class="demo-note">Достигнут предел ответа — 120 символов. Убери один из вариантов.</p>
      <button v-if="modelValue" type="button" class="back-link" @click="editAnswer('')">Очистить выбор</button>
    </template>
  </div>
</template>

<style scoped>
.meeting-tiles { display: grid; gap: 10px; text-align: left; min-width: 0; }
 .meeting-tiles-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.meeting-tile { position: relative; display: grid; grid-template-rows: 1fr auto; align-items: center; justify-items: center; gap: 10px; min-width: 0; min-height: 120px; padding: 14px 8px; border: 2px solid color-mix(in srgb, var(--brand-primary) 24%, transparent); border-radius: 20px; color: inherit; background: var(--surface, #fff); text-align: center; cursor: pointer; font-size: 1rem; line-height: 1.25; overflow-wrap: anywhere; transition: border-color .2s ease, background-color .2s ease; }
.meeting-tile-picture { display: grid; place-items: center; width: 100%; min-height: 50px; font-size: 2.45rem; line-height: 1.2; font-family: "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif; }
.food-illustration { width: 48px; height: 48px; }
.meeting-tile[aria-pressed=true] { border-color: var(--brand-primary); background: color-mix(in srgb, var(--brand-primary) 7%, var(--surface, #fff)); }
.meeting-tile-check { position: absolute; top: 8px; right: 8px; color: var(--brand-primary); }
@media (min-width: 760px) { .meeting-tile { min-height: 132px; } }
@media (prefers-reduced-motion: reduce) { .meeting-tile { transition: none; } }
.meeting-tile:focus-visible { outline: 2px solid var(--brand-primary); outline-offset: 2px; }
</style>
