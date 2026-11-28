<script setup lang="ts">
import type { Background } from '#shared/types/background'
import { particles } from '#shared/utils/background-particles'
const props = defineProps<{ config: Background, page?: boolean }>()
const layer = useTemplateRef<HTMLElement>('layer')
const disabled = useState('ambient-disabled', () => false)
const hidden = ref(false)
const visible = ref(true)
const mobile = ref(false)
const reduced = ref(false)
const items = computed(() => particles(props.config, mobile.value))
const active = computed(() => !disabled.value && !hidden.value && visible.value && !reduced.value)
let observer: IntersectionObserver | undefined
let mobileQuery: MediaQueryList | undefined
let reducedQuery: MediaQueryList | undefined
function syncVisibility() { hidden.value = document.hidden }
function syncMobile() { mobile.value = mobileQuery?.matches ?? false }
function syncReduced() { reduced.value = reducedQuery?.matches ?? false }
onMounted(() => {
  mobileQuery = matchMedia('(max-width: 640px)')
  reducedQuery = matchMedia('(prefers-reduced-motion: reduce)')
  syncMobile(); syncReduced(); syncVisibility()
  mobileQuery.addEventListener('change', syncMobile)
  reducedQuery.addEventListener('change', syncReduced)
  document.addEventListener('visibilitychange', syncVisibility)
  if (layer.value && 'IntersectionObserver' in window) {
    observer = new IntersectionObserver(entries => { visible.value = entries.some(entry => entry.isIntersecting) })
    observer.observe(layer.value)
  }
})
onBeforeUnmount(() => {
  observer?.disconnect()
  mobileQuery?.removeEventListener('change', syncMobile)
  reducedQuery?.removeEventListener('change', syncReduced)
  document.removeEventListener('visibilitychange', syncVisibility)
})
</script>
<template>
  <div ref="layer" class="ambient-layer" :class="{ 'ambient-layer--page': page }" :data-effect="config.effect" :data-paused="!active" aria-hidden="true">
    <template v-if="!disabled && !reduced">
      <span v-for="item in items" :key="item.id" class="ambient-particle" :style="item.style">
        <svg v-if="config.effect === 'hearts'" viewBox="0 0 32 32"><path d="M16 28C11 24 2 17 2 10a7 7 0 0 1 14-1 7 7 0 0 1 14 1c0 7-9 14-14 18Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'flowers'" viewBox="0 0 32 32"><g fill="currentColor"><ellipse cx="16" cy="8" rx="5" ry="8"/><ellipse cx="16" cy="24" rx="5" ry="8"/><ellipse cx="8" cy="16" rx="8" ry="5"/><ellipse cx="24" cy="16" rx="8" ry="5"/></g><circle cx="16" cy="16" r="4" fill="#f3ce73"/></svg>
        <svg v-else-if="config.effect === 'petals'" viewBox="0 0 32 32"><path d="M28 3C10 0 1 10 5 21c4 11 19 8 23-18Z" fill="currentColor"/><path d="M8 25Q18 14 26 6" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/></svg>
        <svg v-else-if="config.effect === 'autumn'" viewBox="0 0 32 32"><path d="M16 2 20 9 26 6 25 14 31 16 24 21 25 26 17 25 16 32 13 25 5 26 7 20 1 16 7 13 6 6 12 9Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'balloons'" viewBox="0 0 32 40"><ellipse cx="16" cy="13" rx="11" ry="13" fill="currentColor"/><path d="m16 25-3 4h6Z" fill="currentColor"/><path d="M16 29q-5 3 0 6t0 5" stroke="currentColor" fill="none"/></svg>
        <svg v-else-if="config.effect === 'stars'" viewBox="0 0 32 32"><path d="m16 1 4.5 10 11 1-8 7 2 11-9.5-6-9.5 6 2-11-8-7 11-1Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'sparkles'" viewBox="0 0 32 32"><path d="M16 0q1 14 16 16-15 2-16 16Q14 18 0 16 14 14 16 0Z" fill="currentColor"/></svg>
        <i v-else />
      </span>
    </template>
  </div>
</template>
