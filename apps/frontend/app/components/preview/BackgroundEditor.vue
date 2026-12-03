<script setup lang="ts">
import { effectLabels, paletteLabels, type Background, type BackgroundPolicy, type Palette } from '#shared/types/background'
import { ArrowLeft } from '@lucide/vue'
import { backgroundColors } from '#shared/utils/background-particles'
import DecorativeBackground from './DecorativeBackground.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
const props = defineProps<{ policy: BackgroundPolicy }>()
const model = defineModel<Background>({ required: true })
const view = defineModel<'effects' | 'palette'>('view', { default: 'effects' })
const activePreview = ref(true)
const paletteView = computed(() => view.value === 'palette' && model.value.effect !== 'none')
const paletteOptions = Object.keys(paletteLabels) as Palette[]
const gridSlots = computed(() => Math.max(props.policy.effects.length, props.policy.effects.some(effect => effect !== 'none') ? paletteOptions.length + 1 : 0))
const emptySlots = computed(() => Math.max(0, gridSlots.value - (paletteView.value ? paletteOptions.length + 1 : props.policy.effects.length)))
const grid = useTemplateRef<HTMLElement>('grid')
function selectEffect(effect: Background['effect']) {
  update('effect', effect)
  view.value = effect === 'none' ? 'effects' : 'palette'
  if (effect !== 'none') void nextTick(() => grid.value?.querySelector<HTMLButtonElement>('[data-palette][aria-pressed=true]')?.focus({ preventScroll: true }))
}
function backToEffects() {
  view.value = 'effects'
  void nextTick(() => grid.value?.querySelector<HTMLButtonElement>('[data-effect-option][aria-pressed=true]')?.focus({ preventScroll: true }))
}
watch(() => model.value.effect, effect => { if (effect === 'none') view.value = 'effects' })
watch(() => props.policy.effects.join(','), () => { view.value = 'effects' })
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
    <div ref="grid" class="ambient-option-grid" :data-view="paletteView ? 'palette' : 'effects'" role="group" :aria-label="paletteView ? 'Палитра' : 'Эффекты'">
      <template v-if="paletteView">
        <button type="button" class="ambient-option ambient-back" aria-label="Назад к эффектам" @click="backToEffects">
          <span class="ambient-sample" aria-hidden="true"><ArrowLeft :size="24" /></span>
          <span class="ambient-back-label">Назад <small>{{ effectLabels[model.effect] }}</small></span>
        </button>
        <button v-for="palette in paletteOptions" :key="palette" type="button" class="ambient-option" :data-palette="palette" :aria-pressed="model.palette === palette" @click="update('palette', palette)">
          <span class="ambient-sample ambient-palette-sample" aria-hidden="true">
            <span v-for="color in backgroundColors({ effect: model.effect, palette })" :key="color" class="ambient-palette-color" :style="{ backgroundColor: color }" />
          </span>
          {{ paletteLabels[palette] }}
        </button>
      </template>
      <template v-else>
        <button v-for="effect in props.policy.effects" :key="effect" type="button" class="ambient-option" :data-effect-option="effect" :aria-pressed="model.effect === effect" @click="selectEffect(effect)">
          <span class="ambient-sample" :data-sample="effect" aria-hidden="true"><DecorativeBackground v-if="effect !== 'none'" :config="sample(effect)" :paused="!activePreview" /></span>
          {{ effectLabels[effect] }}
        </button>
      </template>
      <span v-for="slot in emptySlots" :key="'empty-' + slot" class="ambient-grid-empty" aria-hidden="true" />
    </div>
    <button type="button" class="ambient-toggle" :class="{ 'ambient-toggle-hidden': paletteView }" :disabled="paletteView" :aria-hidden="paletteView || undefined" :aria-pressed="activePreview" @click="activePreview = !activePreview">{{ activePreview ? 'Остановить анимацию' : 'Запустить анимацию' }}</button>
    <template v-if="model.effect !== 'none'">
      <div v-for="level in levels" :key="level.key" class="ambient-level">
        <p class="ambient-level-label">{{ level.label }}</p>
        <BaseSegmented :model-value="nearest(level.values, model[level.key])" :options="level.options" :label="level.label" class="ambient-level-tabs" compact @update:model-value="update(level.key, $event)" />
      </div>
    </template>
  </fieldset>
</template>

<style scoped>
.ambient-option-grid { grid-auto-rows: 108px; }
.ambient-option { grid-template-rows: 54px 1fr; line-height: 1.2; align-items: start; }
.ambient-grid-empty { visibility: hidden; pointer-events: none; }
.ambient-back-label { display: grid; gap: 2px; }
.ambient-back-label small { font-size: .73rem; color: var(--muted); line-height: 1.1; }
.ambient-toggle-hidden { visibility: hidden; }
.ambient-palette-sample { display: flex; align-items: center; justify-content: center; gap: 3px; padding: 5px; background: color-mix(in srgb, var(--occasion-soft, #f7eef2) 45%, transparent); }
.ambient-palette-color { flex: 0 1 17px; width: 17px; aspect-ratio: 1; border-radius: 50%; border: 1px solid #0002; }
.ambient-back .ambient-sample { color: var(--brand-primary); }
</style>
