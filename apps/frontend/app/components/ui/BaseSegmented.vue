<script setup lang="ts" generic="T extends string | number">
import type { Component } from 'vue'

const props = defineProps<{
  label: string
  options: { value: T, label: string, icon?: Component }[]
  compact?: boolean
  block?: boolean
  recipient?: boolean
  disabled?: boolean
}>()
const model = defineModel<T>({ required: true })
const group = useId()
const interactive = ref(false)
onMounted(() => { interactive.value = true })
const paused = useState('ambient-disabled', () => false)
const selectedIndex = computed(() => props.options.findIndex(option => option.value === model.value))
const capsuleStyle = computed(() => {
  const count = Math.max(1, props.options.length)
  const index = Math.max(0, selectedIndex.value)
  const deduction = (10 + 7 * (count - 1)) / count
  return { width: 'calc(' + 100 / count + '% - ' + deduction + 'px)', left: 'calc(' + index * 100 / count + '% + ' + (5 + index * (7 - deduction)) + 'px)' }
})
</script>

<template>
  <fieldset class="base-segmented" :class="{ 'base-segmented--compact': compact, 'base-segmented--block': block }" :data-paused="paused" :disabled="disabled || !interactive" data-magnetic-group>
    <legend class="sr-only">{{ label }}</legend>
    <span v-if="selectedIndex >= 0" class="segmented-capsule" :class="{ 'recipient-capsule': recipient }" :style="capsuleStyle" data-magnetic-motion aria-hidden="true" />
    <label v-for="option in options" :key="option.value" :data-selected="model === option.value">
      <input v-model="model" type="radio" :name="group" :value="option.value" class="segmented-radio" :class="{ 'recipient-radio': recipient }">
      <component :is="option.icon" v-if="option.icon" class="segmented-icon" :size="20" :stroke-width="1.8" aria-hidden="true" />{{ option.label }}
    </label>
  </fieldset>
</template>

<style scoped>
.base-segmented{position:relative;isolation:isolate;display:flex;gap:7px;padding:5px;background:var(--occasion-soft,#f0e9ed);border:0;border-radius:999px;min-width:0;width:min(100%,320px);margin-inline:auto}
.base-segmented:is(.base-segmented--compact,.base-segmented--block){width:100%}
label{flex:1 1 0;min-width:0;min-height:var(--ui-target-size,44px);border-radius:999px;display:flex;align-items:center;justify-content:center;text-align:center;gap:8px;font-size:.95rem;font-weight:650;cursor:pointer;color:var(--muted,#68596a);transition:color var(--ui-motion-fast,.2s);position:relative;overflow-wrap:anywhere;user-select:none}
.segmented-icon{width:20px;height:20px;flex:none;color:currentColor}
.base-segmented--compact label{font-size:clamp(.72rem,2.8vw,.84rem);padding:4px 2px}
.base-segmented:disabled label,.base-segmented:disabled .segmented-radio{cursor:not-allowed}.base-segmented:disabled{opacity:var(--ui-disabled-opacity,.48)}
label[data-selected=true]{color:var(--occasion-accent,var(--brand-primary))}
.segmented-radio{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;margin:0}
label:has(.segmented-radio:focus-visible){outline:2px solid var(--brand-primary);outline-offset:2px}
.segmented-capsule{position:absolute;z-index:-1;pointer-events:none;top:5px;bottom:5px;border-radius:999px;background:#fff;box-shadow:0 3px 10px #45223915;transition:left .32s cubic-bezier(.22,.75,.22,1)}
.base-segmented[data-paused=true] .segmented-capsule,.base-segmented[data-paused=true] label{transition:none}
@media(prefers-reduced-motion:reduce){label,.segmented-capsule{transition:none}}
</style>
