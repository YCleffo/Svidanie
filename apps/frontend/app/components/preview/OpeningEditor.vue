<script setup lang="ts">
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseColorPicker from '~/components/ui/BaseColorPicker.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import { openingEffectLabels, type Opening, type OpeningMode, type OpeningEffect } from '#shared/utils/recipient-flow'
defineProps<{ existingPin?: boolean, previewOnSelect?: boolean }>()
const emit = defineEmits<{ previewEffect: [effect: OpeningEffect] }>()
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
const effects = Object.entries(openingEffectLabels) as [OpeningEffect, string][]
const sampleColors = ['#e98795', '#e7bf61', '#91bde5', '#95c5a7', '#b29add', '#f0b37d']
const samplePositions = [[22,25,-24],[48,16,15],[77,30,32],[15,65,-15],[52,57,10],[80,75,-35]]
function selectEffect(effect: OpeningEffect) {
  opening.value = { ...opening.value, effect }
  emit('previewEffect', effect)
}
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
      <label v-else class="field">Таймер в минутах (1–1440)<input v-model.number="minutes" type="number" min="1" max="1440" step="1" class="ui-input" placeholder="Например, 60"></label>
      <p class="demo-note">Это ограничивает доступ к содержимому, но не отправляет сообщение. Отложенная отправка настраивается после публикации в личном кабинете.</p>
      <label class="field">Текст ожидания<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Ещё не время!"/></label>
    </template>
    <template v-else-if="opening.mode === 'scratch'">
      <BaseColorPicker v-model="opening.scratch_color" label="Цвет защитного слоя" />
      <label class="field">Надпись на фоне<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Сотри фон, чтобы открыть"/></label>
    </template>
    <label v-else-if="opening.mode === 'envelope'" class="field">Текст под конвертом<textarea v-model="opening.hint" class="ui-input" maxlength="240" rows="2" placeholder="Для тебя кое-что есть"/></label>
    <template v-else-if="opening.mode === 'pin'">
      <label class="field">Вопрос<textarea v-model="opening.pin_question" class="ui-input" maxlength="240" rows="2" placeholder="Например, когда мы познакомились?"/></label>
      <BasePasswordField v-model="pin"  label="Правильный ответ (только цифры)" inputmode="numeric" autocomplete="new-password" maxlength="8" pattern="[0-9]{1,8}" :placeholder="existingPin ? 'Пусто — сохранить текущий код' : 'От 1 до 8 цифр'" />
      <p class="demo-note">Получатель увидит вопрос и количество цифр, но не ответ.</p>
    </template>
    <fieldset class="ambient-editor opening-effects">
      <legend>Эффект при открытии</legend>
      <div class="ambient-option-grid opening-effect-grid">
        <button v-for="[effect, label] in effects" :key="effect" type="button" class="ambient-option" :data-opening-effect="effect" :aria-pressed="(opening.effect ?? 'confetti') === effect" @click="selectEffect(effect)">
          <span class="ambient-sample opening-effect-sample" :data-burst-effect="effect" aria-hidden="true">
            <i v-for="(point, index) in (effect === 'none' ? [] : samplePositions)" :key="index" class="opening-effect-piece" :style="{ left: point[0] + '%', top: point[1] + '%', '--sample-rotation': point[2] + 'deg', '--burst-color': sampleColors[index] }" />
          </span>
          {{ label }}
        </button>
      </div>
      <p class="demo-note">{{ previewOnSelect ? 'Нажми на карточку, чтобы посмотреть эффект в живом предпросмотре. Повторное нажатие запускает его снова.' : 'Эффект проигрывается один раз при открытии.' }}</p>
    </fieldset>
  </fieldset>
</template>
<style scoped>
.opening-editor{border:0;padding:0;min-width:0}
.opening-editor legend{font-weight:750;margin-bottom:12px}
.opening-effects{display:grid;gap:10px}
.opening-effect-grid{grid-auto-rows:108px}
.opening-effect-grid .ambient-option{grid-template-rows:54px 1fr;line-height:1.2;align-items:start}
.opening-effect-sample{position:relative;width:100%}
.opening-effect-piece{position:absolute;width:12px;height:14px;background:var(--burst-color);border-radius:2px;transform:translate(-50%,-50%) rotate(var(--sample-rotation));opacity:.85}
.opening-effect-grid [aria-pressed=true] .opening-effect-piece{animation:opening-sample-in .48s ease-out both}
@keyframes opening-sample-in{from{opacity:0;transform:translate(-50%,0) rotate(0)}to{opacity:.85;transform:translate(-50%,-50%) rotate(var(--sample-rotation))}}
@media(prefers-reduced-motion:reduce){.opening-effect-grid .opening-effect-piece{animation:none}}

</style>