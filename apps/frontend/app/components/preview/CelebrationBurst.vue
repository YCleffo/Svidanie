<script setup lang="ts">
const props = defineProps<{ trigger: number, fountain?: boolean }>()
const disabled = useState('ambient-disabled', () => false)
const show = ref(false)
const hidden = ref(false)
let motion: MediaQueryList | undefined
function syncVisibility() { hidden.value = document.hidden }
function syncMotion() { if (motion?.matches) show.value = false }
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  motion.addEventListener('change', syncMotion)
  document.addEventListener('visibilitychange', syncVisibility)
  syncVisibility()
})
watch(() => props.trigger, value => {
  show.value = value > 0 && !disabled.value && !document.hidden && !motion?.matches
})
onBeforeUnmount(() => {
  motion?.removeEventListener('change', syncMotion)
  document.removeEventListener('visibilitychange', syncVisibility)
})
</script>
<template>
  <div v-if="show" :key="trigger" class="ambient-burst" :data-paused="disabled || hidden" :data-disabled="disabled" :class="{ 'ambient-burst--fountain': fountain }" aria-hidden="true" @animationend="show = false">
    <span v-for="index in 14" :key="index" :style="{ '--burst-angle': (index * 360 / 14) + 'deg', '--burst-distance': (48 + (index % 4) * 21) + 'px', '--fountain-x': ((index - 7) * 15) + 'px', '--fountain-y': (-140 - (index % 5) * 28) + 'px', '--burst-color': ['#e98795','#e7bf61','#91bde5','#95c5a7'][index % 4] }" />
  </div>
</template>
