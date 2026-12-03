<script setup lang="ts">
const props = defineProps<{ trigger: number, fountain?: boolean, envelope?: boolean, origin?: { x: number, y: number } }>()
const disabled = useState('ambient-disabled', () => false)
const show = ref(false)
const hidden = ref(false)
const count = computed(() => props.envelope ? 36 : 14)
const colors = ['#e98795','#e7bf61','#91bde5','#95c5a7','#b29add','#f0b37d']
function piece(index: number) {
  const angle = index * 137.508 * Math.PI / 180
  const distance = 80 + (index % 7) * 23
  return {
    '--burst-angle': (index * 360 / count.value) + 'deg',
    '--burst-distance': (48 + (index % 4) * 21) + 'px',
    '--fountain-x': ((index - 7) * 15) + 'px',
    '--fountain-y': (-140 - (index % 5) * 28) + 'px',
    '--burst-color': colors[index % colors.length],
    '--paper-x': (Math.cos(angle) * distance).toFixed(1) + 'px',
    '--paper-y': (Math.sin(angle) * distance - 55).toFixed(1) + 'px',
    '--paper-spin': ((index % 2 ? 1 : -1) * (180 + index % 5 * 75)) + 'deg',
    '--paper-delay': ((index % 5) * 18) + 'ms',
    '--paper-duration': (950 + (index % 6) * 80) + 'ms',
    '--paper-width': (5 + index % 5 * 2) + 'px',
    '--paper-height': (8 + index % 4 * 3) + 'px',
  }
}
function finish(event: AnimationEvent) {
  if (!props.envelope || (event.target as HTMLElement).dataset.last === 'true') show.value = false
}
let motion: MediaQueryList | undefined
function syncVisibility() { hidden.value = document.hidden }
function syncMotion() { if (motion?.matches) show.value = false }
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  motion.addEventListener('change', syncMotion)
  document.addEventListener('visibilitychange', syncVisibility)
  syncVisibility()
})
watch(disabled, value => { if (value) show.value = false })
watch(() => props.trigger, value => {
  show.value = value > 0 && !disabled.value && !document.hidden && !motion?.matches
})
onBeforeUnmount(() => {
  motion?.removeEventListener('change', syncMotion)
  document.removeEventListener('visibilitychange', syncVisibility)
})
</script>
<template>
  <div v-if="show" :key="trigger" class="ambient-burst" :data-paused="disabled || hidden" :data-disabled="disabled" :style="origin ? { '--burst-origin-x': origin.x + 'px', '--burst-origin-y': origin.y + 'px' } : undefined" :class="{ 'ambient-burst--fountain': fountain, 'ambient-burst--envelope': envelope && !fountain }" aria-hidden="true" @animationend="finish">
    <span v-for="index in count" :key="index" :data-last="index === 29" :style="piece(index)" />
  </div>
</template>
