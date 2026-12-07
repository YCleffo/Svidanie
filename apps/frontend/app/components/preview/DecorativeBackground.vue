<script setup lang="ts">
import type { Background } from '#shared/types/background'
import { particles, spaceTwinkles } from '#shared/utils/background-particles'
const props = defineProps<{ config: Background, page?: boolean, paused?: boolean }>()
const layer = useTemplateRef<HTMLElement>('layer')
const disabled = useState('ambient-disabled', () => false)
const hidden = ref(false)
const visible = ref(true)
const mobile = ref(false)
const reduced = ref(false)
const height = ref(480)
const width = ref(320)
// Vue useId is stable across SSR hydration and unique for every layer.
const layerId = useId()
const seed = Array.from(layerId).reduce((hash, char) => Math.imul(hash, 31) + char.charCodeAt(0) | 0, props.page ? 53 : 17)
const items = computed(() => {
  const values = particles(props.config, mobile.value, height.value, seed)
  return ['sparkles', 'stars'].includes(props.config.effect) ? spaceTwinkles(values, width.value, height.value) : values
})
let resize: ResizeObserver | undefined
function measure() {
  const el = layer.value
  if (!el || props.config.effect === 'none') return
  const h = el.clientHeight, w = el.clientWidth
  if (h && w) { height.value = h; width.value = w }
}
watch(() => props.config.effect, measure, { flush: 'post' })
const active = computed(() => !props.paused && !disabled.value && !hidden.value && visible.value && !reduced.value)
let observer: IntersectionObserver | undefined
let mobileQuery: MediaQueryList | undefined
let reducedQuery: MediaQueryList | undefined
function syncVisibility() { hidden.value = document.hidden }
function syncMobile() { mobile.value = mobileQuery?.matches ?? false }
function syncReduced() { reduced.value = reducedQuery?.matches ?? false }
onMounted(() => {
  mobileQuery = matchMedia('(max-width: 640px)')
  reducedQuery = matchMedia('(prefers-reduced-motion: reduce)')
  syncMobile(); syncReduced(); syncVisibility(); measure()
  if (layer.value && 'ResizeObserver' in window) {
    resize = new ResizeObserver(measure)
    resize.observe(layer.value)
  } else window.addEventListener('resize', measure)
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
  resize?.disconnect()
  window.removeEventListener('resize', measure)
  mobileQuery?.removeEventListener('change', syncMobile)
  reducedQuery?.removeEventListener('change', syncReduced)
  document.removeEventListener('visibilitychange', syncVisibility)
})
</script>
<template>
  <div ref="layer" class="ambient-layer" :class="{ 'ambient-layer--page': page }" :data-effect="config.effect" :data-paused="!active" :data-disabled="disabled" :style="{ '--ambient-travel': height + 'px' }" aria-hidden="true">
    <template v-if="!reduced">
      <span v-for="item in items" :key="config.effect + ':' + item.id" class="ambient-particle" :data-depth="item.depth" :style="item.style">
        <svg v-if="config.effect === 'hearts'" viewBox="0 0 32 32"><path d="M16 28C11 24 2 17 2 10a7 7 0 0 1 14-1 7 7 0 0 1 14 1c0 7-9 14-14 18Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'flowers'" viewBox="0 0 32 32"><g fill="currentColor"><ellipse v-for="petal in 5" :key="petal" cx="16" cy="8.5" rx="6" ry="8" :transform="'rotate(' + petal * 72 + ' 16 16)'"/></g><circle cx="16" cy="16" r="4.5" fill="#f3ce73"/><circle cx="15" cy="15" r="1.5" fill="#fff4c9"/></svg>
        <svg v-else-if="config.effect === 'petals'" viewBox="0 0 32 32"><path d="M28 3C10 0 1 10 5 21c4 11 19 8 23-18Z" fill="currentColor"/><path d="M8 25Q18 14 26 6" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="1.5"/></svg>
        <svg v-else-if="config.effect === 'autumn'" viewBox="0 0 32 32"><path d="M16 2 20 9 26 6 25 14 31 16 24 21 25 26 17 25 16 32 13 25 5 26 7 20 1 16 7 13 6 6 12 9Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'balloons'" viewBox="0 0 32 40"><ellipse cx="16" cy="13" rx="11" ry="13" fill="currentColor"/><ellipse cx="11" cy="8" rx="2.3" ry="4.3" fill="white" opacity=".55" transform="rotate(25 11 8)"/><path d="m16 25-3 4h6Z" fill="currentColor"/><path d="M16 29q-5 3 0 6t0 5" stroke="currentColor" fill="none"/></svg>
        <svg v-else-if="config.effect === 'stars'" viewBox="0 0 32 32"><path d="m16 1 4.5 10 11 1-8 7 2 11-9.5-6-9.5 6 2-11-8-7 11-1Z" fill="currentColor"/></svg>
        <svg v-else-if="config.effect === 'sparkles'" viewBox="0 0 32 32"><path d="M16 0q1 14 16 16-15 2-16 16Q14 18 0 16 14 14 16 0Z" fill="currentColor"/></svg>
        <i v-else />
      </span>
    </template>
  </div>
</template>
