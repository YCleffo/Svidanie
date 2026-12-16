<script setup lang="ts">
import { Check, ChevronDown } from '@lucide/vue'
defineProps<{ label: string }>()
const model = defineModel<string>({ required: true })
const id = useId()
const expanded = ref(false)
const root = useTemplateRef<HTMLElement>('root')
const trigger = useTemplateRef<HTMLButtonElement>('trigger')
function close(restore = false) {
  if (!expanded.value) return
  expanded.value = false
  if (restore) trigger.value?.focus({ preventScroll: true })
}
function outside(event: Event) {
  if (expanded.value && root.value && !event.composedPath().includes(root.value)) close()
}
onMounted(() => {
  document.addEventListener('click', outside)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', outside)
})
const hex = ref(model.value.toUpperCase())
const hue = ref(0)
const saturation = ref(0)
const brightness = ref(1)
const presets = [
  { name: 'Розовый', color: '#D9A7B8' }, { name: 'Лавандовый', color: '#B9A7D8' },
  { name: 'Голубой', color: '#A8C9E1' }, { name: 'Шалфей', color: '#A8C5B1' },
  { name: 'Персиковый', color: '#E8B39C' }, { name: 'Золотой', color: '#DFC28A' },
  { name: 'Серебристый', color: '#BFC5CF' }, { name: 'Полуночный', color: '#505875' },
]
const vividPresets = [
  { name: 'Фуксия', color: '#FF3D7F' }, { name: 'Фиолетовый', color: '#8B5CF6' },
  { name: 'Небесный', color: '#0EA5E9' }, { name: 'Изумруд', color: '#10B981' },
  { name: 'Коралловый', color: '#FF6B35' }, { name: 'Янтарный', color: '#FFB000' },
  { name: 'Электрик', color: '#4F6DF5' }, { name: 'Индиго', color: '#4338CA' },
]
function readColor(color: string) {
  if (!/^#[0-9a-f]{6}$/i.test(color)) return
  const [r, g, b] = [1, 3, 5].map(offset => parseInt(color.slice(offset, offset + 2), 16) / 255) as [number, number, number]
  const max = Math.max(r, g, b), min = Math.min(r, g, b), delta = max - min
  brightness.value = max
  saturation.value = max ? delta / max : 0
  if (delta) hue.value = ((max === r ? (g - b) / delta : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4) * 60 + 360) % 360
}
function writeColor() {
  const h = hue.value / 60, c = brightness.value * saturation.value, x = c * (1 - Math.abs(h % 2 - 1)), m = brightness.value - c
  const rgb = h < 1 ? [c, x, 0] : h < 2 ? [x, c, 0] : h < 3 ? [0, c, x] : h < 4 ? [0, x, c] : h < 5 ? [x, 0, c] : [c, 0, x]
  hex.value = '#' + rgb.map(v => Math.round((v + m) * 255).toString(16).padStart(2, '0')).join('').toUpperCase()
  model.value = hex.value
}
watch(model, value => {
  if (value.toUpperCase() === hex.value) return
  hex.value = value.toUpperCase()
  readColor(value)
})
readColor(model.value)
function choose(color: string) { hex.value = color.toUpperCase(); readColor(color); model.value = hex.value }
function setHue(event: Event) { hue.value = Number((event.target as HTMLInputElement).value); writeColor() }
function editHex(event: Event) {
  hex.value = (event.target as HTMLInputElement).value.toUpperCase()
  if (/^#[0-9A-F]{6}$/.test(hex.value)) choose(hex.value)
}
function point(event: PointerEvent) {
  const el = event.currentTarget as HTMLElement
  const rect = el.getBoundingClientRect()
  saturation.value = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width))
  brightness.value = 1 - Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))
  writeColor()
}
function start(event: PointerEvent) {
  if (event.button !== 0) return
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
  point(event)
}
function move(event: PointerEvent) {
  if ((event.currentTarget as HTMLElement).hasPointerCapture(event.pointerId)) point(event)
}
function arrows(event: KeyboardEvent) {
  const offsets: Record<string, [number, number]> = { ArrowLeft: [-.025, 0], ArrowRight: [.025, 0], ArrowUp: [0, .025], ArrowDown: [0, -.025] }
  const offset = offsets[event.key]
  if (!offset) return
  event.preventDefault()
  saturation.value = Math.max(0, Math.min(1, saturation.value + offset[0]))
  brightness.value = Math.max(0, Math.min(1, brightness.value + offset[1]))
  writeColor()
}
</script>
<template>
  <div ref="root" class="color-picker" role="group" :aria-label="label" @keydown.esc.stop.prevent="close(true)">
    <p class="color-picker-label">{{ label }}</p>
    <div class="color-swatches" role="group" aria-label="Спокойные цвета">
      <button v-for="item in presets" :key="item.color" type="button" class="color-swatch" :aria-label="item.name" :aria-pressed="model.toUpperCase() === item.color" :style="{ '--swatch': item.color }" @click="choose(item.color)"><Check v-if="model.toUpperCase() === item.color" :size="17" :stroke-width="2.5" aria-hidden="true" /></button>
    </div>
    <div class="color-swatches" role="group" aria-label="Яркие цвета">
      <button v-for="item in vividPresets" :key="item.color" type="button" class="color-swatch" :aria-label="item.name" :aria-pressed="model.toUpperCase() === item.color" :style="{ '--swatch': item.color }" data-vivid @click="choose(item.color)"><Check v-if="model.toUpperCase() === item.color" :size="17" :stroke-width="2.5" aria-hidden="true" /></button>
    </div>
    <button ref="trigger" type="button" class="color-custom" :aria-expanded="expanded" :aria-controls="id" @click="expanded = !expanded">
      <span class="color-current" :style="{ background: model }" aria-hidden="true"/><span>Свой цвет</span><span class="color-value">{{ model.toUpperCase() }}</span><ChevronDown :size="18" :class="{ 'color-open': expanded }" aria-hidden="true"/>
    </button>
    <div v-if="expanded" :id="id" class="color-panel">
      <div class="color-square" :style="{ backgroundColor: 'hsl(' + hue + ' 100% 50%)' }" tabindex="0" role="group" aria-label="Насыщенность и яркость. Используйте стрелки клавиатуры" @pointerdown="start" @pointermove="move" @keydown="arrows">
        <span class="color-cursor" :style="{ left: saturation * 100 + '%', top: (1 - brightness) * 100 + '%' }" aria-hidden="true"/>
      </div>
      <label class="color-picker-field">Оттенок<input :value="hue" class="color-hue" type="range" min="0" max="359" step="1" @input="setHue"></label>
      <label class="color-picker-field">HEX<input class="ui-input color-hex" :value="hex" placeholder="#A43B54" maxlength="7" spellcheck="false" autocomplete="off" :aria-invalid="!/^#[0-9A-F]{6}$/.test(hex)" @input="editHex" @blur="hex = model.toUpperCase()"></label>
    </div>
  </div>
</template>
<style scoped>
.color-picker{display:grid;gap:10px;min-width:0}
.color-picker-label{font-size:.92rem;font-weight:600;margin:0}
.color-swatches{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:6px}
.color-swatch{aspect-ratio:1;max-width:44px;min-width:0;display:grid;place-items:center;border:1px solid color-mix(in srgb,var(--swatch) 72%,#403040);border-radius:50%;background:var(--swatch);color:#26333b;cursor:pointer}
.color-swatch[aria-pressed=true]{outline:2px solid var(--brand-primary);outline-offset:2px}
.color-swatch svg{filter:drop-shadow(0 0 2px white)}
.color-swatch[data-vivid]{color:#fff}
.color-swatch[data-vivid] svg{filter:drop-shadow(0 0 2px #0009)}
.color-custom{display:flex;align-items:center;gap:10px;padding:8px 12px;min-height:var(--ui-control-height);border:1px solid var(--line);border-radius:var(--ui-control-radius);background:var(--surface);text-align:left;cursor:pointer;font-size:.88rem}
.color-current{width:27px;height:27px;flex:none;border:1px solid #0002;border-radius:50%}
.color-value{margin-left:auto;font-variant-numeric:tabular-nums;color:var(--muted);font-size:.78rem}
.color-custom svg{color:var(--brand-primary);transition:rotate var(--ui-motion-fast) ease;flex:none}.color-custom .color-open{rotate:180deg}
.color-panel{display:grid;gap:12px;padding:12px;border:1px solid var(--line);border-radius:16px;background:white}
.color-square{height:142px;border-radius:12px;position:relative;background-image:linear-gradient(to top,#000,transparent),linear-gradient(to right,#fff,transparent);touch-action:none;cursor:crosshair;overflow:hidden}
.color-cursor{position:absolute;width:16px;height:16px;border:2px solid white;border-radius:50%;translate:-50% -50%;box-shadow:0 0 0 1px #0008;pointer-events:none}
.color-picker-field{display:grid;grid-template-columns:minmax(0,1fr);min-width:0;gap:6px;font-size:.82rem;color:var(--muted)}
.color-hue{appearance:none;width:100%;height:15px;border-radius:999px;background:linear-gradient(to right,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00);cursor:pointer}
.color-hue::-webkit-slider-thumb{appearance:none;width:20px;height:20px;border-radius:50%;border:3px solid white;background:var(--brand-primary);box-shadow:0 0 0 1px #0005}
.color-hue::-moz-range-thumb{width:15px;height:15px;border-radius:50%;border:3px solid white;background:var(--brand-primary)}
.color-hex{width:100%;min-width:0;box-sizing:border-box;font-variant-numeric:tabular-nums;text-transform:uppercase}
@media(max-width:400px){.color-swatches{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(prefers-reduced-motion:reduce){.color-custom svg{transition:none}}
</style>