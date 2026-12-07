<script setup lang="ts">
import { Play, Pause, Volume2, VolumeX, Maximize, Music2 } from '@lucide/vue'
import type { LocalMedia } from '#shared/utils/media-preview'
const props = withDefaults(defineProps<{ media: LocalMedia, imageAlt?: string, active?: boolean }>(), { active: true, imageAlt: undefined })
const player = useTemplateRef<HTMLMediaElement>('player')
const container = useTemplateRef<HTMLElement>('container')
const playing = ref(false)
const elapsed = ref(0)
const duration = ref(0)
const muted = ref(false)
const failed = ref(false)
const silent = computed(() => muted.value)
const motionPaused = useState('ambient-disabled', () => false)
const progress = computed(() => duration.value > 0 ? Math.min(100, Math.max(0, elapsed.value / duration.value * 100)) : 0)
// Native timeupdate keeps the timeline current without rendering Vue at 60 Hz.
let observer: IntersectionObserver | undefined
function pauseInvisibleVideo() {
  if (props.media.kind === 'video' && document.hidden) player.value?.pause()
}
onMounted(() => {
  document.addEventListener('visibilitychange', pauseInvisibleVideo)
  if (container.value && 'IntersectionObserver' in window) {
    observer = new IntersectionObserver(entries => {
      if (props.media.kind === 'video' && entries.every(entry => !entry.isIntersecting)) player.value?.pause()
    })
    observer.observe(container.value)
  }
})
function sync() {
  const el = player.value
  if (!el) return
  playing.value = !el.paused && !el.ended
  elapsed.value = Number.isFinite(el.currentTime) ? el.currentTime : 0
  duration.value = Number.isFinite(el.duration) ? el.duration : 0
  muted.value = el.muted
}
function format(seconds: number) {
  const total = Math.floor(Math.max(0, seconds))
  const minutes = Math.floor(total / 60)
  return minutes + ':' + String(total % 60).padStart(2, '0')
}
async function toggle() {
  const el = player.value
  if (!el || !props.active) return
  if (!el.paused) { el.pause(); return }
  failed.value = false
  try {
    await el.play()
    if (!props.active || player.value !== el || (props.media.kind === 'video' && document.hidden)) el.pause()
  } catch (error) {
    if (player.value === el && !(error instanceof DOMException && error.name === 'AbortError')) failed.value = true
  }
}
function seek(event: Event) {
  const el = player.value
  if (el && duration.value > 0) { el.currentTime = Number((event.target as HTMLInputElement).value); sync() }
}
function toggleMute() {
  const el = player.value
  if (!el) return
  el.muted = !el.muted
  sync()
}
async function fullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else if (container.value?.requestFullscreen) await container.value.requestFullscreen()
    else (player.value as HTMLVideoElement & { webkitEnterFullscreen?: () => void } | null)?.webkitEnterFullscreen?.()
  } catch { /* fullscreen may not be available inside a webview */ }
}
watch(() => props.media.url, () => {
  player.value?.pause()
  elapsed.value = 0; duration.value = 0; playing.value = false; failed.value = false
})
watch(() => props.active, active => { if (active === false) player.value?.pause() })
onBeforeUnmount(() => {
  observer?.disconnect()
  document.removeEventListener('visibilitychange', pauseInvisibleVideo)
  player.value?.pause()
})
</script>

<template>
  <div ref="container" class="local-media-preview" :class="{ 'lovrenta-player': media.kind !== 'image' }" :data-kind="media.kind" :data-playing="playing" :data-paused="motionPaused" :data-magnetic="media.kind === 'image' ? '' : undefined">
    <img v-if="media.kind === 'image'" :src="media.url" decoding="async" :alt="imageAlt ?? 'Выбранное изображение'">
    <template v-else>
      <component
:is="media.kind === 'audio' ? 'audio' : 'video'" :key="media.url" ref="player" :src="media.url" preload="metadata" playsinline
        @click="media.kind === 'video' && toggle()" @loadedmetadata="sync" @durationchange="sync" @timeupdate="sync" @play="sync" @pause="sync" @ended="sync" @volumechange="sync" @error="failed = true" />
      <div v-if="media.kind === 'audio'" class="player-track">
        <Music2 :size="17" aria-hidden="true" />
        <span :title="media.name">{{ media.name || 'Аудиозапись' }}</span>
      </div>
      <div class="player-controls">
        <button type="button" class="player-play" data-magnetic :aria-label="playing ? 'Пауза' : 'Воспроизвести'" @click="toggle"><span class="player-face" data-magnetic-motion><Pause v-if="playing" :size="18" :stroke-width="2" aria-hidden="true" /><Play v-else :size="18" :stroke-width="2" aria-hidden="true" /></span></button>
        <div class="player-timeline">
          <div class="player-seek" :style="{ '--progress': progress + '%' }" :data-disabled="!duration">
            <div class="player-rail" aria-hidden="true"><span class="player-fill" /><span class="player-thumb" /></div>
            <input type="range" min="0" :max="duration || 1" step="0.1" :value="elapsed" :disabled="!duration" aria-label="Перемотка" :aria-valuetext="format(elapsed) + ' из ' + format(duration)" @input="seek">
          </div>
          <div class="player-times"><span>{{ format(elapsed) }}</span><span>{{ format(duration) }}</span></div>
        </div>
        <button type="button" class="player-mute" data-magnetic :aria-label="silent ? 'Включить звук' : 'Выключить звук'" :data-muted="silent" @click="toggleMute"><span class="player-face" data-magnetic-motion><VolumeX v-if="silent" :size="18" aria-hidden="true" /><Volume2 v-else :size="18" aria-hidden="true" /></span></button>
        <button v-if="media.kind === 'video'" type="button" data-magnetic aria-label="Полноэкранный режим" @click="fullscreen"><span class="player-face" data-magnetic-motion><Maximize :size="18" aria-hidden="true" /></span></button>
      </div>
      <p v-if="failed" role="status" class="player-error">Не удалось воспроизвести файл. Проверьте формат и попробуйте снова.</p>
    </template>
  </div>
</template>

<style scoped>
.lovrenta-player {
  --player-accent: var(--brand-primary,#a7466d);
  --player-rail: color-mix(in srgb,var(--player-accent) 20%,transparent);
  --player-hover: color-mix(in srgb,var(--player-accent) 9%,transparent);
  display:grid;gap:9px;min-width:0;
  background:color-mix(in srgb,var(--surface,#fff) 95%,var(--player-accent));
  border:1px solid color-mix(in srgb,var(--player-accent) 13%,transparent);
  border-radius:14px;padding:11px 12px;color:var(--player-accent);overflow:hidden;
}
.lovrenta-player audio{display:none}
.lovrenta-player video{width:100%;max-height:65dvh;object-fit:contain;background:#151316;border-radius:10px}
.player-track{display:flex;align-items:center;gap:8px;min-width:0;text-align:left;font-size:.84rem;font-weight:650;padding:0 2px}
.player-track svg{flex:none}
.player-track span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.player-controls{display:flex;align-items:center;gap:9px;min-width:0}
.player-controls button{display:grid;place-items:center;flex:none;width:36px;height:42px;border:0;border-radius:10px;color:inherit;background:transparent;padding:0;cursor:pointer;touch-action:manipulation}
.player-controls .player-play{width:42px;height:42px}
.player-face{display:grid;place-items:center;width:100%;height:100%;border-radius:11px;background:transparent;pointer-events:none;transition:background-color .22s ease,color .22s ease}
.player-play .player-face{background:var(--player-accent);color:var(--brand-foreground,#fff)}
.player-controls button:focus-visible{outline:2px solid var(--player-accent);outline-offset:3px}
.player-controls button:active .player-face{background:color-mix(in srgb,var(--player-accent) 17%,transparent)}
.player-play:active .player-face{background:color-mix(in srgb,var(--player-accent) 78%,var(--surface,#fff))}
.player-mute[data-muted=true] .player-face{background:var(--player-hover)}
.player-timeline{display:grid;gap:0;flex:1;min-width:0}
.player-seek{position:relative;height:25px;min-width:0;display:flex;align-items:center;isolation:isolate}
.player-rail{position:absolute;inset-inline:6px;top:50%;height:4px;margin-top:-2px;border-radius:999px;background:var(--player-rail);pointer-events:none;transition:height .2s ease,margin-top .2s ease}
.player-fill{position:absolute;inset-block:0;left:0;width:var(--progress);background:var(--player-accent);border-radius:inherit}
.player-thumb{position:absolute;left:var(--progress);top:50%;width:12px;height:12px;border-radius:50%;background:var(--player-accent);transform:translate(-50%,-50%);opacity:0;transition:opacity .18s ease;pointer-events:none}
.lovrenta-player[data-playing=true][data-paused=false] .player-fill{transition:width .22s linear}
.lovrenta-player[data-playing=true][data-paused=false] .player-thumb{transition:opacity .18s ease,left .22s linear}
.lovrenta-player .player-seek:has(input:active) :is(.player-fill,.player-thumb){transition:none}
.player-seek input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer;touch-action:pan-y}
.player-seek input:disabled{cursor:default}
.player-seek[data-disabled=true]{opacity:.5}
.player-seek:has(input:focus-visible) .player-rail,.player-seek:has(input:active) .player-rail{height:6px;margin-top:-3px}
.player-seek:has(input:focus-visible) .player-thumb,.player-seek:has(input:active) .player-thumb{opacity:1}
.player-seek:has(input:focus-visible){outline:2px solid var(--player-accent);outline-offset:2px;border-radius:8px}
.player-times{display:flex;justify-content:space-between;padding-inline:6px;font-size:.7rem;line-height:1.3;font-variant-numeric:tabular-nums;color:var(--muted,var(--player-accent))}
.player-error{font-size:.78rem;color:var(--muted,var(--player-accent))}
.lovrenta-player[data-kind=video]{position:relative;padding:0;gap:0;background:#151316;border:0;border-radius:14px}
.lovrenta-player[data-kind=video] video{border-radius:inherit;cursor:pointer;display:block}
.lovrenta-player[data-kind=video] .player-controls{
  position:absolute;inset:auto 8px 8px;z-index:2;padding:5px 8px;gap:6px;
  border-radius:12px;background:color-mix(in srgb,var(--surface,#fff) 93%,var(--player-accent));
  box-shadow:0 3px 16px #0002;opacity:1;transition:opacity .22s ease,translate .22s ease;
}
.lovrenta-player[data-kind=video] .player-controls button{height:36px;width:32px}
.lovrenta-player[data-kind=video] .player-controls .player-play{width:36px}
.lovrenta-player[data-kind=video][data-playing=true] .player-controls{opacity:0;translate:0 5px;pointer-events:none}
.lovrenta-player[data-kind=video][data-playing=true]:has(.player-controls :focus-visible) .player-controls{opacity:1;translate:0 0;pointer-events:auto}
@media(hover:hover) and (pointer:fine){
  .lovrenta-player[data-kind=video][data-playing=true]:hover .player-controls{opacity:1;translate:0 0;pointer-events:auto}
}
.lovrenta-player[data-kind=video] .player-error{padding:8px;background:var(--surface,#fff)}
.lovrenta-player:fullscreen{background:#151316;color:var(--player-accent);align-content:center}
.lovrenta-player:fullscreen .player-controls{inset:auto 12px 12px}
.lovrenta-player:fullscreen video{max-height:85dvh}
@media(hover:hover) and (pointer:fine){
  .player-controls button:hover .player-face{background:var(--player-hover)}
  .player-controls .player-play:hover .player-face{background:color-mix(in srgb,var(--player-accent) 88%,var(--surface,#fff))}
  .player-seek:not([data-disabled=true]):hover .player-rail{height:6px;margin-top:-3px}
  .player-seek:not([data-disabled=true]):hover .player-thumb{opacity:1}
}
@media(prefers-reduced-motion:reduce){.lovrenta-player[data-playing=true][data-paused=false] :is(.player-fill,.player-thumb),.player-face,.player-rail,.player-thumb,.player-controls{transition:none}}
.lovrenta-player[data-paused=true] :is(.player-face,.player-rail,.player-thumb,.player-controls){transition:none}
@media(max-width:480px){.lovrenta-player{padding:10px}.player-controls{gap:5px}}
</style>
