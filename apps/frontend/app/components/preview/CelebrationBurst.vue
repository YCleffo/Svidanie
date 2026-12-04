<script setup lang="ts">
import type { OpeningEffect } from '#shared/utils/recipient-flow'
const props = withDefaults(defineProps<{ trigger: number, fountain?: boolean, envelope?: boolean, opening?: boolean, effect?: OpeningEffect, origin?: { x: number, y: number } }>(), { effect: 'confetti', origin: undefined })
const disabled = useState('ambient-disabled', () => false)
const show = ref(false)
const hidden = ref(false)
const count = computed(() => props.envelope || props.opening ? (props.effect === 'balloons' ? 18 : 36) : 14)
const colors = ['#e98795','#e7bf61','#91bde5','#95c5a7','#b29add','#f0b37d']
function piece(index: number) {
  const angle = index * 137.508 * Math.PI / 180
  const distance = 80 + (index % 7) * 23
  return {
    '--burst-angle': (index * 360 / count.value) + 'deg',
    '--burst-distance': (48 + (index % 4) * 21) + 'px',
    '--fountain-x': ((index - 7) * 15) + 'px',
    '--fountain-y': (-140 - (index % 5) * 28) + 'px',
    '--burst-color': (props.effect === 'hearts' || props.effect === 'petals' ? ['#c84b76','#e98795','#f0b0bd','#d78ca7'] : props.effect === 'stars' || props.effect === 'sparkles' ? ['#e7bf61','#d4a84a','#f4d88c','#b29add'] : colors)[index % (['hearts','petals','stars','sparkles'].includes(props.effect) ? 4 : colors.length)],
    '--paper-x': (Math.cos(angle) * distance).toFixed(1) + 'px',
    '--paper-y': (Math.sin(angle) * distance - 55).toFixed(1) + 'px',
    '--paper-spin': ((index % 2 ? 1 : -1) * (180 + index % 5 * 75)) + 'deg',
    '--paper-delay': ((index % 5) * 18) + 'ms',
    '--paper-duration': (950 + (index % 6) * 80) + 'ms',
    '--paper-width': (5 + index % 5 * 2) + 'px',
    '--paper-height': (8 + index % 4 * 3) + 'px',
  }
}
let cleanup: ReturnType<typeof setTimeout> | undefined
function stop() { show.value = false; if (cleanup) clearTimeout(cleanup); cleanup = undefined }
function finish(event: AnimationEvent) {
  if (!props.envelope && !props.opening) stop()
  else if ((event.target as HTMLElement).dataset.last === 'true') stop()
}
let motion: MediaQueryList | undefined
function syncVisibility() { hidden.value = document.hidden; if (hidden.value) stop() }
function syncMotion() { if (motion?.matches) stop() }
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  motion.addEventListener('change', syncMotion)
  document.addEventListener('visibilitychange', syncVisibility)
  syncVisibility()
})
watch(disabled, value => { if (value) stop() })
watch(() => props.trigger, value => {
  stop()
  show.value = value > 0 && props.effect !== 'none' && !disabled.value && !document.hidden && !motion?.matches
  if (show.value) cleanup = setTimeout(stop, props.effect === 'balloons' ? 2000 : 1600)
})
watch(() => props.effect, value => { if (value === 'none') stop() })
onBeforeUnmount(() => {
  stop()
  motion?.removeEventListener('change', syncMotion)
  document.removeEventListener('visibilitychange', syncVisibility)
})
</script>
<template>
  <div v-if="show" :key="trigger" class="ambient-burst" :data-burst-effect="effect" :data-paused="disabled || hidden" :data-disabled="disabled" :style="origin ? { '--burst-origin-x': origin.x + 'px', '--burst-origin-y': origin.y + 'px' } : undefined" :class="{ 'ambient-burst--fountain': fountain, 'ambient-burst--envelope': (envelope || opening) && !fountain }" aria-hidden="true" @animationend="finish">
    <span v-for="index in count" :key="index" :data-last="index === (effect === 'balloons' ? 14 : 29)" :style="piece(index)" />
  </div>
</template>
