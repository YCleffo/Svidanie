<script setup lang="ts">
import { effectLabels, paletteLabels, type Background, type BackgroundPolicy } from '#shared/types/background'
import DecorativeBackground from './DecorativeBackground.vue'
const props = defineProps<{ policy: BackgroundPolicy }>()
const model = defineModel<Background>({ required: true })
const activePreview = ref(false)
function update<K extends keyof Background>(key: K, value: Background[K]) { model.value = { ...model.value, [key]: value } }
function sample(effect: Background['effect']): Background { return { ...model.value, effect, density: 1 } }
</script>
<template>
  <fieldset class="editor-content ambient-editor">
    <legend>Анимация фона</legend>
    <div class="ambient-option-grid">
      <button v-for="effect in props.policy.effects" :key="effect" type="button" class="ambient-option" :aria-pressed="model.effect === effect" @click="update('effect', effect)">
        <span class="ambient-sample" :data-sample="effect" aria-hidden="true"><DecorativeBackground v-if="activePreview && model.effect === effect" :config="sample(effect)" /><span v-else>{{ { none: '—', snow: '❄', hearts: '♡', petals: '❧', flowers: '✿', confetti: '▪', balloons: '○', stars: '☆', sparkles: '✧', bubbles: '◌', autumn: '❦', fireflies: '✦' }[effect] }}</span></span>
        {{ effectLabels[effect] }}
      </button>
    </div>
    <button type="button" class="ambient-toggle" :aria-pressed="activePreview" @click="activePreview = !activePreview">{{ activePreview ? 'Остановить мини-превью' : 'Анимировать мини-превью' }}</button>
    <template v-if="model.effect !== 'none'">
      <label class="field">Интенсивность: {{ model.density }}<input v-model.number="model.density" type="range" min="1" :max="policy.max_density" step="1"></label>
      <label class="field">Скорость: {{ model.speed }}<input v-model.number="model.speed" type="range" min="1" :max="policy.max_speed" step="1"></label>
      <label class="field">Непрозрачность: {{ model.opacity }}%<input v-model.number="model.opacity" type="range" min="20" :max="policy.max_opacity" step="1"></label>
      <label class="field">Палитра<select v-model="model.palette" class="ui-input"><option v-for="(label, value) in paletteLabels" :key="value" :value="value">{{ label }}</option></select></label>
    </template>
  </fieldset>
</template>
