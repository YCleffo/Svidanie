<script setup lang="ts">
const props = defineProps<{ color: string, hint: string, disabled?: boolean }>()
const emit = defineEmits<{ reveal: [] }>()
const logicalWidth = 320, brushRadius = 28, cols = 64
const revealThreshold = .34
const viewHeight = ref(180)
const rows = computed(() => Math.max(1, Math.round(cols * viewHeight.value / logicalWidth)))
const motionPaused = useState('ambient-disabled', () => false)
let revealTimer: ReturnType<typeof setTimeout> | undefined
let resizeObserver: ResizeObserver | undefined
const finishing = ref(false)
const cleared = ref<number[]>([])
const strokes = ref<string[]>([])
const coverage = computed(() => Math.round(cleared.value.length / (cols * rows.value) * 100))
const maskId = 'scratch-' + useId()
const surface = useTemplateRef<HTMLButtonElement>('surface')
const complete = ref(false)
let pointerId: number | undefined
let previous: { x: number, y: number } | undefined
function measure() {
  const rect = surface.value?.getBoundingClientRect()
  if (!rect?.width || !rect.height) return
  const next = Math.max(1, Math.round(logicalWidth * rect.height / rect.width))
  if (next === viewHeight.value) return
  viewHeight.value = next
  if (cleared.value.length || strokes.value.length) {
    cleared.value = []
    strokes.value = []
    previous = undefined
    pointerId = undefined
  }
}
onMounted(() => {
  measure()
  if (!surface.value || !('ResizeObserver' in window)) return
  resizeObserver = new ResizeObserver(measure)
  resizeObserver.observe(surface.value)
})
onBeforeUnmount(() => {
  if (revealTimer) clearTimeout(revealTimer)
  resizeObserver?.disconnect()
})
function reveal() {
  if (complete.value || finishing.value || props.disabled) return
  finishing.value = true
  const finish = () => {
    complete.value = true
    emit('reveal')
  }
  if (motionPaused.value || window.matchMedia('(prefers-reduced-motion: reduce)').matches) finish()
  else revealTimer = setTimeout(finish, 450)
}
function erase(event: PointerEvent) {
  if (pointerId !== event.pointerId || complete.value || finishing.value || props.disabled || !surface.value) return
  const r = surface.value.getBoundingClientRect()
  const x = Math.max(0, Math.min(logicalWidth, (event.clientX - r.left) / r.width * logicalWidth))
  const y = Math.max(0, Math.min(viewHeight.value, (event.clientY - r.top) / r.height * viewHeight.value))
  const last = previous ?? { x, y }
  const next = new Set(cleared.value)
  const cellWidth = logicalWidth / cols, cellHeight = viewHeight.value / rows.value
  const dx = x - last.x, dy = y - last.y
  const lengthSquared = dx * dx + dy * dy
  const minCol = Math.max(0, Math.floor((Math.min(x, last.x) - brushRadius) / cellWidth))
  const maxCol = Math.min(cols - 1, Math.floor((Math.max(x, last.x) + brushRadius) / cellWidth))
  const minRow = Math.max(0, Math.floor((Math.min(y, last.y) - brushRadius) / cellHeight))
  const maxRow = Math.min(rows.value - 1, Math.floor((Math.max(y, last.y) + brushRadius) / cellHeight))
  for (let row = minRow; row <= maxRow; row++) for (let col = minCol; col <= maxCol; col++) {
    const px = (col + .5) * cellWidth, py = (row + .5) * cellHeight
    const t = lengthSquared ? Math.max(0, Math.min(1, ((px - last.x) * dx + (py - last.y) * dy) / lengthSquared)) : 0
    if (Math.hypot(px - last.x - dx * t, py - last.y - dy * t) <= brushRadius) next.add(row * cols + col)
  }
  const line = 'M' + last.x.toFixed(1) + ' ' + last.y.toFixed(1) + 'L' + x.toFixed(1) + ' ' + y.toFixed(1)
  strokes.value = [...strokes.value, line]
  previous = { x, y }
  cleared.value = [...next]
}
function start(event: PointerEvent) {
  if (!event.isPrimary || event.button !== 0 || props.disabled || finishing.value || complete.value || pointerId !== undefined) return
  previous = undefined
  pointerId = event.pointerId
  surface.value?.setPointerCapture(event.pointerId)
  erase(event)
}
function stop(event: PointerEvent) {
  if (pointerId !== event.pointerId) return
  pointerId = undefined
  previous = undefined
  if (event.type === 'pointerup' && cleared.value.length >= cols * rows.value * revealThreshold) reveal()
}
function activate(event: MouseEvent) {
  if (event.detail === 0) reveal()
}
</script>
<template>
  <div class="scratch-reveal">
    <button ref="surface" type="button" class="scratch-surface" aria-label="Открыть" :disabled="disabled" :data-finishing="finishing" :data-coverage="coverage" :style="{ '--scratch-color': color }" @click="activate" @pointerdown="start" @pointermove="erase" @pointerup="stop" @pointercancel="stop" @lostpointercapture="stop">
      <span class="scratch-underlay" aria-hidden="true">Твоё послание</span>
      <svg class="scratch-layer" :viewBox="'0 0 ' + logicalWidth + ' ' + viewHeight" preserveAspectRatio="none" aria-hidden="true">
        <defs><mask :id="maskId" maskUnits="userSpaceOnUse"><rect :width="logicalWidth" :height="viewHeight" fill="white"/><path :d="strokes.join(' ')" stroke="black" :stroke-width="brushRadius * 2" stroke-linecap="round" fill="none"/></mask></defs>
        <rect :width="logicalWidth" :height="viewHeight" fill="var(--scratch-color)" :mask="'url(#' + maskId + ')'"/>
      </svg>
      <span v-if="!cleared.length" class="scratch-hint" aria-hidden="true">{{ hint || 'Проведи пальцем или мышью' }}</span>
    </button>
  </div>
</template>
<style scoped>
.scratch-reveal{position:absolute;inset:0;z-index:1}
.scratch-surface{position:absolute;inset:0;width:100%;height:100%;border:0;padding:0;border-radius:inherit;overflow:hidden;touch-action:none;user-select:none;cursor:grab;background:#fff}
.scratch-surface:focus-visible{outline:2px solid var(--brand-ink);outline-offset:-4px}
.scratch-underlay{position:absolute;inset:0;display:grid;place-items:center;color:var(--card-ink);font-weight:750}
.scratch-layer{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;transition:opacity 450ms ease-out}
.scratch-surface[data-finishing=true] .scratch-layer{opacity:0}
@media(prefers-reduced-motion:reduce){.scratch-layer{transition:none}}
.scratch-hint{position:absolute;inset:0;display:grid;place-items:center;margin:0;padding:18px;color:#fff;text-shadow:0 1px 5px #0009;pointer-events:none;font-weight:700}
</style>
