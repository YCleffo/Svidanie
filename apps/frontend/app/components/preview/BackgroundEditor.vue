<script setup lang="ts">
import { effectLabels, paletteLabels, type Background, type BackgroundPolicy } from '#shared/types/background'
import DecorativeBackground from './DecorativeBackground.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
const props = defineProps<{ policy: BackgroundPolicy }>()
const model = defineModel<Background>({ required: true })
const activePreview = ref(true)
function update<K extends keyof Background>(key: K, value: Background[K]) { model.value = { ...model.value, [key]: value } }
function sample(effect: Background['effect']): Background { return { ...model.value, effect, density: 1 } }
const levels = computed(() => [
  { key: 'density' as const, label: 'Интенсивность', names: ['Мало', 'Средне', 'Много'], values: [1, Math.min(2, props.policy.max_density), props.policy.max_density] },
  { key: 'speed' as const, label: 'Скорость', names: ['Медленно', 'Средне', 'Быстро'], values: [1, Math.min(2, props.policy.max_speed), props.policy.max_speed] },
  { key: 'opacity' as const, label: 'Непрозрачность', names: ['Легко', 'Средне', 'Ярко'], values: [20, Math.round((20 + props.policy.max_opacity) / 2), props.policy.max_opacity] },
].map(group => ({ ...group, options: group.values.map((value, i) => ({ value, label: group.names[i]! })).filter((option, i, all) => all.findIndex(item => item.value === option.value) === i) })))
function nearest(values: number[], value: number) {
  return values.reduce((best, current) => Math.abs(current - value) < Math.abs(best - value) ? current : best)
}
</script>
<template>
  <fieldset class="editor-content ambient-editor">
    <legend>Анимация фона</legend>
    <div class="ambient-option-grid">
      <button v-for="effect in props.policy.effects" :key="effect" type="button" class="ambient-option" :aria-pressed="model.effect === effect" @click="update('effect', effect)">
        <span class="ambient-sample" :data-sample="effect" aria-hidden="true"><DecorativeBackground v-if="effect !== 'none'" :config="sample(effect)" :paused="!activePreview" /></span>
        {{ effectLabels[effect] }}
      </button>
    </div>
    <button type="button" class="ambient-toggle" :aria-pressed="activePreview" @click="activePreview = !activePreview">{{ activePreview ? 'Остановить анимацию' : 'Запустить анимацию' }}</button>
    <template v-if="model.effect !== 'none'">
      <div v-for="level in levels" :key="level.key" class="ambient-level">
        <p class="ambient-level-label">{{ level.label }}</p>
        <BaseSegmented :model-value="nearest(level.values, model[level.key])" :options="level.options" :label="level.label" class="ambient-level-tabs" compact @update:model-value="update(level.key, $event)" />
      </div>
      <label class="field">Палитра<select v-model="model.palette" class="ui-input"><option v-for="(label, value) in paletteLabels" :key="value" :value="value">{{ label }}</option></select></label>
    </template>
  </fieldset>
</template>
