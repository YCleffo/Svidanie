<script setup lang="ts">
const props = defineProps<{ label: string, suffix: string, values: number[], value: number }>()
const emit = defineEmits<{ select: [value: number] }>()
const wheel = useTemplateRef<HTMLElement>('wheel')
const rowHeight = 40
const pad = (value: number) => String(value).padStart(2, '0')
let settle: ReturnType<typeof setTimeout> | undefined
function center() {
  if (settle) clearTimeout(settle)
  const index = props.values.indexOf(props.value)
  if (wheel.value && index >= 0 && Math.abs(wheel.value.scrollTop - index * rowHeight) > 1) wheel.value.scrollTop = index * rowHeight
}
function choose(value: number) {
  if (!props.values.includes(value)) return
  emit('select', value)
  nextTick(center)
}
function scroll() {
  if (settle) clearTimeout(settle)
  settle = setTimeout(() => {
    if (!wheel.value) return
    const index = Math.round(wheel.value.scrollTop / rowHeight)
    const value = props.values[index]
    if (value !== undefined && value !== props.value) choose(value)
  }, 100)
}
function mouseWheel(event: WheelEvent) {
  if (event.ctrlKey || !event.deltaY || Math.abs(event.deltaX) > Math.abs(event.deltaY)) return
  event.preventDefault()
  const el = wheel.value
  if (!el || !props.values.length) return
  if (settle) clearTimeout(settle)
  const index = Math.round(el.scrollTop / rowHeight)
  const next = Math.max(0, Math.min(props.values.length - 1, index + Math.sign(event.deltaY)))
  const value = props.values[next]
  if (value === undefined) return
  el.scrollTop = next * rowHeight
  choose(value)
}
function keys(event: KeyboardEvent) {
  const index = props.values.indexOf(props.value)
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? props.values.length - 1 : event.key === 'ArrowUp' ? index - 1 : event.key === 'ArrowDown' ? index + 1 : null
  if (next === null) return
  event.preventDefault()
  const value = props.values[Math.max(0, Math.min(props.values.length - 1, next))]
  if (value !== undefined) choose(value)
}
watch(wheel, (element, _, onCleanup) => {
  if (!element) return
  const track = element
  let wasVisible = false
  function centerOnReveal() {
    const visible = track.clientHeight > 0
    // The first resize of a popover may arrive after the wheel has already
    // been scrolled. Align an untouched wheel, but don't undo that input.
    if (visible && !wasVisible && track.scrollTop === 0) center()
    wasVisible = visible
  }
  const observer = new ResizeObserver(centerOnReveal)
  observer.observe(element)
  onCleanup(() => observer.disconnect())
  centerOnReveal()
}, { flush: 'post' })
watch([() => props.value, () => props.values.join(',')], center, { flush: 'post' })
onBeforeUnmount(() => { if (settle) clearTimeout(settle) })
</script>
<template>
  <div class="time-wheel-shell">
    <div class="time-wheel-highlight" aria-hidden="true"/>
    <div ref="wheel" class="time-wheel" role="group" :aria-label="label" tabindex="0" @scroll.passive="scroll" @wheel="mouseWheel" @keydown="keys">
      <button v-for="item in values" :key="item" type="button" :aria-label="pad(item) + ' ' + suffix" :aria-pressed="item === value" :data-wheel-value="item" tabindex="-1" @click="choose(item)">{{ pad(item) }}</button>
    </div>
  </div>
</template>
<style scoped>
.time-wheel-shell{position:relative;min-width:0;isolation:isolate}
.time-wheel{position:relative;height:200px;overflow-y:auto;overscroll-behavior-y:contain;scroll-snap-type:y mandatory;scrollbar-width:none;padding-block:80px;box-sizing:border-box;touch-action:pan-y;mask-image:linear-gradient(transparent,#000 25%,#000 75%,transparent)}
.time-wheel::-webkit-scrollbar{display:none}
.time-wheel button{display:block;width:100%;height:40px;min-height:40px;padding:0;border:0;border-radius:12px;scroll-snap-align:center;font-size:1.1rem;color:var(--muted);font-variant-numeric:tabular-nums;transition:color .2s;cursor:pointer}
.time-wheel button[aria-pressed=true]{color:var(--occasion-accent,var(--brand-primary));font-weight:750}
.time-wheel-highlight{position:absolute;top:80px;height:40px;inset-inline:4px;background:var(--occasion-soft,#f0e9ed);border-radius:12px;pointer-events:none;z-index:-1}
@media(prefers-reduced-motion:reduce){.time-wheel button{transition:none}}
</style>
