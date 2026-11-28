<script setup lang="ts">
const props = defineProps<{ trigger: number, fountain?: boolean }>()
const disabled = useState('ambient-disabled', () => false)
const show = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined
watch(() => props.trigger, value => {
  if (timer) clearTimeout(timer)
  show.value = value > 0 && !disabled.value && !document.hidden && !matchMedia('(prefers-reduced-motion: reduce)').matches
  if (show.value) timer = setTimeout(() => { show.value = false }, 1100)
})
onBeforeUnmount(() => { if (timer) clearTimeout(timer) })
</script>
<template>
  <div v-if="show && !disabled" :key="trigger" class="ambient-burst" :class="{ 'ambient-burst--fountain': fountain }" aria-hidden="true">
    <span v-for="index in 14" :key="index" :style="{ '--burst-angle': (index * 360 / 14) + 'deg', '--burst-distance': (48 + (index % 4) * 21) + 'px', '--fountain-x': ((index - 7) * 15) + 'px', '--fountain-y': (-140 - (index % 5) * 28) + 'px', '--burst-color': ['#e98795','#e7bf61','#91bde5','#95c5a7'][index % 4] }" />
  </div>
</template>
