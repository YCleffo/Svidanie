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
const illustrations: Record<OptionField, string> = { food: '🍽️', drinks: '🥤', place: '📍', activity: '🎯' }
const pictograms: [RegExp, string][] = [
  [/пицц/i, '🍕'], [/бургер/i, '🍔'], [/ролл|суши/i, '🍣'], [/паст/i, '🍝'], [/стейк|шашлык/i, '🥩'], [/рыб/i, '🐟'], [/салат|поке/i, '🥗'], [/рамен|суп/i, '🍜'], [/пельмен|вареник/i, '🥟'], [/мясо/i, '🍖'], [/десерт|торт/i, '🍰'], [/морожен/i, '🍨'], [/блин/i, '🥞'], [/выпеч/i, '🥐'], [/завтрак/i, '🍳'],
  [/кофе/i, '☕'], [/чай/i, '🍵'], [/лимонад/i, '🍋'], [/сок/i, '🧃'], [/коктейл/i, '🍹'], [/вино/i, '🍷'], [/вода/i, '💧'], [/матч/i, '🍵'], [/какао/i, '☕'], [/смузи/i, '🍓'], [/молоч/i, '🥛'], [/компот/i, '🧃'],
  [/кино/i, '🎬'], [/боулинг/i, '🎳'], [/велосип/i, '🚲'], [/прогул/i, '🚶'], [/парк/i, '🌳'], [/караоке/i, '🎤'], [/квест/i, '🔐'], [/музе|выстав/i, '🖼️'], [/театр/i, '🎭'], [/концерт/i, '🎵'], [/игр/i, '🎲'], [/фото/i, '📸'], [/спорт/i, '🏃'], [/ресторан|кафе/i, '🍽️'], [/дом/i, '🏡'], [/пикник/i, '🧺'],
]
function picture(value: string) { return pictograms.find(([pattern]) => pattern.test(value))?.[1] ?? illustrations[props.field] }
const id = useId()
</script>

<template>
  <div class="meeting-tiles" role="group" :aria-label="'Выбор: ' + (label || 'Место')">
    <div v-if="choices.length" class="meeting-tiles-grid">
      <button v-for="choice in choices" :key="choice" type="button" class="meeting-tile" :aria-pressed="modelValue === choice" @click="emit('update:modelValue', choice)">
        <span class="meeting-tile-picture" aria-hidden="true">{{ picture(choice) }}<Check v-if="modelValue === choice" class="meeting-tile-check" :size="18" /></span>
        <span>{{ choice }}</span>
      </button>
    </div>
    <template v-if="field !== 'place'">
      <label :for="id" class="field-label">{{ label }}</label>
      <input :id="id" class="ui-input" :value="modelValue ?? ''" :placeholder="placeholder || 'Свой вариант'" maxlength="120" @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)">
      <button v-if="modelValue" type="button" class="back-link" @click="emit('update:modelValue', '')">Очистить выбор</button>
    </template>
  </div>
</template>

<style scoped>
.meeting-tiles { display: grid; gap: 10px; text-align: left; min-width: 0; }
 .meeting-tiles-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.meeting-tile { position: relative; display: grid; grid-template-rows: 1fr auto; align-items: center; justify-items: center; gap: 10px; min-width: 0; min-height: 120px; padding: 14px 8px; border: 2px solid color-mix(in srgb, var(--brand-primary) 24%, transparent); border-radius: 20px; color: inherit; background: var(--surface, #fff); text-align: center; cursor: pointer; font-size: 1rem; line-height: 1.25; overflow-wrap: anywhere; transition: border-color .2s ease, background-color .2s ease; }
.meeting-tile-picture { display: grid; place-items: center; width: 100%; min-height: 50px; font-size: 2.45rem; line-height: 1.2; font-family: "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif; }
.meeting-tile[aria-pressed=true] { border-color: var(--brand-primary); background: color-mix(in srgb, var(--brand-primary) 7%, var(--surface, #fff)); }
.meeting-tile-check { position: absolute; top: 8px; right: 8px; color: var(--brand-primary); }
@media (min-width: 760px) { .meeting-tile { min-height: 132px; } }
@media (prefers-reduced-motion: reduce) { .meeting-tile { transition: none; } }
.meeting-tile:focus-visible { outline: 2px solid var(--brand-primary); outline-offset: 2px; }
</style>
