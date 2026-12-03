<script setup lang="ts">
const props = defineProps<{ color: string, hint: string, disabled?: boolean }>()
const emit = defineEmits<{ reveal: [] }>()
const width = 320, height = 180, brushRadius = 20
const cols = 64, rows = 36
const revealThreshold = .88
const motionPaused = useState('ambient-disabled', () => false)
let revealTimer: ReturnType<typeof setTimeout> | undefined
const finishing = ref(false)
onBeforeUnmount(() => { if (revealTimer) clearTimeout(revealTimer) })
const cleared = ref<number[]>([])
const strokes = ref<string[]>([])
const maskId = 'scratch-' + useId()
const surface = useTemplateRef<HTMLElement>('surface')
const active = ref(false)
const complete = ref(false)
let previous: { x: number, y: number } | undefined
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
  if (!active.value || complete.value || finishing.value || props.disabled || !surface.value) return
  const r = surface.value.getBoundingClientRect()
  const x = Math.max(0, Math.min(320, (event.clientX - r.left) / r.width * 320))
  const y = Math.max(0, Math.min(180, (event.clientY - r.top) / r.height * 180))
  const last = previous ?? { x, y }
  const next = new Set(cleared.value)
  const cellWidth = width / cols, cellHeight = height / rows
  const dx = x - last.x, dy = y - last.y
  const lengthSquared = dx * dx + dy * dy
  const minCol = Math.max(0, Math.floor((Math.min(x, last.x) - brushRadius) / cellWidth))
  const maxCol = Math.min(cols - 1, Math.floor((Math.max(x, last.x) + brushRadius) / cellWidth))
  const minRow = Math.max(0, Math.floor((Math.min(y, last.y) - brushRadius) / cellHeight))
  const maxRow = Math.min(rows - 1, Math.floor((Math.max(y, last.y) + brushRadius) / cellHeight))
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
  if (event.button !== 0 || props.disabled || finishing.value || complete.value || active.value) return
  previous = undefined
  active.value = true
  surface.value?.setPointerCapture(event.pointerId)
  erase(event)
}
function stop() {
  const wasActive = active.value
  active.value = false
  previous = undefined
  if (wasActive && cleared.value.length >= cols * rows * revealThreshold) reveal()
}
</script>
<template>
  <div class="scratch-reveal">
    <div ref="surface" class="scratch-surface" :data-finishing="finishing" :data-coverage="Math.round(cleared.length / (cols * rows) * 100)" :style="{ '--scratch-color': color }" aria-hidden="true" @pointerdown="start" @pointermove="erase" @pointerup="stop" @pointercancel="stop" @lostpointercapture="stop">
      <div class="scratch-underlay">Твоё послание</div>
      <svg class="scratch-layer" viewBox="0 0 320 180" preserveAspectRatio="none">
        <defs><mask :id="maskId" maskUnits="userSpaceOnUse"><rect width="320" height="180" fill="white"/><path :d="strokes.join(' ')" stroke="black" :stroke-width="brushRadius * 2" stroke-linecap="round" fill="none"/></mask></defs>
        <rect width="320" height="180" fill="var(--scratch-color)" :mask="'url(#' + maskId + ')'"/>
      </svg>
      <p v-if="!cleared.length" class="scratch-hint">{{ hint || 'Сотри фон пальцем или мышью' }}</p>
    </div>
    <button type="button" class="back-link" :disabled="disabled || complete || finishing" @click="reveal">Открыть без жеста</button>
  </div>
</template>
<style scoped>
.scratch-reveal{width:100%;display:grid;gap:12px;justify-items:center}
.scratch-surface{position:relative;width:min(100%,320px);height:180px;border-radius:24px;overflow:hidden;touch-action:none;user-select:none;cursor:grab;background:#fff}
.scratch-underlay{position:absolute;inset:0;display:grid;place-items:center;color:var(--card-ink);font-weight:750}
.scratch-layer{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;transition:opacity 450ms ease-out}
.scratch-surface[data-finishing=true] .scratch-layer{opacity:0}
@media(prefers-reduced-motion:reduce){.scratch-layer{transition:none}}
.scratch-hint{position:absolute;inset:0;display:grid;place-items:center;margin:0;padding:18px;color:#fff;text-shadow:0 1px 5px #0009;pointer-events:none;font-weight:700}
</style>