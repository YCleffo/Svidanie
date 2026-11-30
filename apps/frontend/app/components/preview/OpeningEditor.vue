<script setup lang="ts">
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseColorPicker from '~/components/ui/BaseColorPicker.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import type { Opening, OpeningMode } from '#shared/utils/recipient-flow'
defineProps<{ existingPin?: boolean }>()
const opening = defineModel<Opening>({ required: true })
const pin = defineModel<string>('pin', { required: true })
const opensAt = defineModel<string>('opensAt', { required: true })
const choices: { value: OpeningMode, label: string }[] = [
  { value: 'none', label: 'Сразу к приглашению' },
  { value: 'envelope', label: 'Конверт' },
  { value: 'scheduled', label: 'Открытие по времени' },
  { value: 'scratch', label: 'Стереть фон' },
  { value: 'pin', label: 'Код из цифр' },
]
const timings = [{ value: 'absolute' as const, label: 'В выбранное время' }, { value: 'on_open' as const, label: 'Таймер с открытия' }]
const minutes = computed({ get: () => opening.value.delay_seconds / 60, set: value => { opening.value.delay_seconds = Number(value) * 60 } })
watch(pin, value => { if (/^[0-9]{1,8}$/.test(value)) opening.value.pin_digits = value.length })
</script>
<template>
  <fieldset class="editor-content opening-editor">
    <legend>Как открыть приглашение?</legend>
    <div class="option-list">
      <button v-for="choice in choices" :key="choice.value" type="button" class="option-button" :aria-pressed="opening.mode === choice.value" @click="opening.mode = choice.value">{{ choice.label }}</button>
    </div>
    <template v-if="opening.mode === 'scheduled'">
      <BaseSegmented v-model="opening.timing" :options="timings" label="Как считать время открытия" compact />
      <BaseTemporalPicker v-if="opening.timing === 'absolute'" v-model="opensAt" mode="datetime-local" preserve-existing label="Дата и время открытия (местное время)" required />
      <label v-else class="field">Таймер в минутах (1–1440)<input v-model.number="minutes" type="number" min="1" max="1440" step="1" class="ui-input"></label>
      <label class="field">Текст ожидания<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Ещё не время!"/></label>
    </template>
    <template v-else-if="opening.mode === 'scratch'">
      <BaseColorPicker v-model="opening.scratch_color" label="Цвет защитного слоя" />
      <label class="field">Надпись на фоне<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Сотри фон, чтобы открыть"/></label>
    </template>
    <label v-else-if="opening.mode === 'envelope'" class="field">Текст под конвертом<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Для тебя кое-что есть"/></label>
    <template v-else-if="opening.mode === 'pin'">
      <label class="field">Вопрос<textarea v-model="opening.pin_question" class="ui-input" maxlength="240" rows="2" placeholder="Например, когда мы познакомились?"/></label>
      <label class="field">Правильный ответ (только цифры)<input v-model="pin" type="password" inputmode="numeric" autocomplete="new-password" maxlength="8" pattern="[0-9]{1,8}" class="ui-input" :placeholder="existingPin ? 'Пусто — сохранить текущий код' : 'От 1 до 8 цифр'"></label>
      <p class="demo-note">Получатель увидит вопрос и количество цифр, но не ответ.</p>
    </template>
  </fieldset>
</template>
<style scoped>
.opening-editor{border:0;padding:0;min-width:0}
.opening-editor legend{font-weight:750;margin-bottom:12px}

</style>