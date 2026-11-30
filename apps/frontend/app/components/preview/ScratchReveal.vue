<script setup lang="ts">
const props = defineProps<{ color: string, hint: string, disabled?: boolean }>()
const emit = defineEmits<{ reveal: [] }>()
const cols = 16, rows = 8
const cleared = ref<number[]>([])
const strokes = ref<string[]>([])
const maskId = 'scratch-' + useId()
const surface = useTemplateRef<HTMLElement>('surface')
const active = ref(false)
const complete = ref(false)
let previous: { x: number, y: number } | undefined
function reveal() {
  if (complete.value || props.disabled) return
  complete.value = true
  emit('reveal')
}
function erase(event: PointerEvent) {
  if (!active.value || complete.value || props.disabled || !surface.value) return
  const r = surface.value.getBoundingClientRect()
  const x = Math.max(0, Math.min(320, (event.clientX - r.left) / r.width * 320))
  const y = Math.max(0, Math.min(180, (event.clientY - r.top) / r.height * 180))
  const last = previous ?? { x, y }
  const next = new Set(cleared.value)
  const count = Math.max(1, Math.ceil(Math.hypot(x - last.x, y - last.y) / 8))
  for (let i = 0; i <= count; i++) {
    const cx = Math.floor((last.x + (x - last.x) * i / count) / 320 * cols)
    const cy = Math.floor((last.y + (y - last.y) * i / count) / 180 * rows)
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const col = cx + dx, row = cy + dy
      if (col >= 0 && col < cols && row >= 0 && row < rows) next.add(row * cols + col)
    }
  }
  const line = 'M' + last.x.toFixed(1) + ' ' + last.y.toFixed(1) + 'L' + x.toFixed(1) + ' ' + y.toFixed(1)
  strokes.value = [...strokes.value, line]
  previous = { x, y }
  cleared.value = [...next]
  if (next.size >= cols * rows * .55) reveal()
}
function start(event: PointerEvent) {
  if (event.button !== 0 || props.disabled) return
  previous = undefined
  active.value = true
  surface.value?.setPointerCapture(event.pointerId)
  erase(event)
}
function stop() { active.value = false; previous = undefined }
</script>
<template>
  <div class="scratch-reveal">
    <div ref="surface" class="scratch-surface" :style="{ '--scratch-color': color }" aria-hidden="true" @pointerdown="start" @pointermove="erase" @pointerup="stop" @pointercancel="stop" @lostpointercapture="stop">
      <div class="scratch-underlay">Твоё послание</div>
      <svg class="scratch-layer" viewBox="0 0 320 180" preserveAspectRatio="none">
        <defs><mask :id="maskId" maskUnits="userSpaceOnUse"><rect width="320" height="180" fill="white"/><path :d="strokes.join(' ')" stroke="black" stroke-width="40" stroke-linecap="round" fill="none"/></mask></defs>
        <rect width="320" height="180" fill="var(--scratch-color)" :mask="'url(#' + maskId + ')'"/>
      </svg>
      <p v-if="!cleared.length" class="scratch-hint">{{ hint || 'Сотри фон пальцем или мышью' }}</p>
    </div>
    <button type="button" class="back-link" :disabled="disabled || complete" @click="reveal">Открыть без жеста</button>
  </div>
</template>
<style scoped>
.scratch-reveal{width:100%;display:grid;gap:12px;justify-items:center}
.scratch-surface{position:relative;width:min(100%,320px);height:180px;border-radius:24px;overflow:hidden;touch-action:none;user-select:none;cursor:grab;background:#fff}
.scratch-underlay{position:absolute;inset:0;display:grid;place-items:center;color:var(--card-ink);font-weight:750}
.scratch-layer{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
.scratch-hint{position:absolute;inset:0;display:grid;place-items:center;margin:0;padding:18px;color:#fff;text-shadow:0 1px 5px #0009;pointer-events:none;font-weight:700}
</style>