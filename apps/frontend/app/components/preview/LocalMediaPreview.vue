<script setup lang="ts">
import { Play, Pause, Volume2, VolumeX, Maximize, Music2 } from '@lucide/vue'
import type { LocalMedia } from '#shared/utils/media-preview'
const props = defineProps<{ media: LocalMedia, imageAlt?: string }>()
const player = useTemplateRef<HTMLMediaElement>('player')
const container = useTemplateRef<HTMLElement>('container')
const playing = ref(false)
const elapsed = ref(0)
const duration = ref(0)
const volume = ref(1)
const muted = ref(false)
const failed = ref(false)
const silent = computed(() => muted.value || volume.value === 0)
let lastAudibleVolume = 1
function sync() {
  const el = player.value
  if (!el) return
  playing.value = !el.paused && !el.ended
  elapsed.value = Number.isFinite(el.currentTime) ? el.currentTime : 0
  duration.value = Number.isFinite(el.duration) ? el.duration : 0
  volume.value = el.volume
  if (el.volume > 0) lastAudibleVolume = el.volume
  muted.value = el.muted
}
function format(seconds: number) {
  const total = Math.floor(Math.max(0, seconds))
  const minutes = Math.floor(total / 60)
  return minutes + ':' + String(total % 60).padStart(2, '0')
}
async function toggle() {
  const el = player.value
  if (!el) return
  if (!el.paused) { el.pause(); return }
  failed.value = false
  try { await el.play() } catch { failed.value = true }
}
function seek(event: Event) {
  const el = player.value
  if (el && duration.value > 0) { el.currentTime = Number((event.target as HTMLInputElement).value); sync() }
}
function changeVolume(event: Event) {
  const el = player.value
  if (el) { el.volume = Number((event.target as HTMLInputElement).value); el.muted = false; sync() }
}
function toggleMute() {
  const el = player.value
  if (!el) return
  if (el.volume === 0) {
    el.volume = lastAudibleVolume
    el.muted = false
  } else {
    el.muted = !el.muted
  }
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
onBeforeUnmount(() => player.value?.pause())
</script>

<template>
  <div ref="container" class="local-media-preview" :class="{ 'loventra-player': media.kind !== 'image' }" :data-kind="media.kind" :data-magnetic="media.kind === 'image' ? '' : undefined">
    <img v-if="media.kind === 'image'" :src="media.url" :alt="imageAlt ?? 'Выбранное изображение'">
    <template v-else>
      <component
:is="media.kind === 'audio' ? 'audio' : 'video'" :key="media.url" ref="player" :src="media.url" preload="metadata" playsinline
        @loadedmetadata="sync" @durationchange="sync" @timeupdate="sync" @play="sync" @pause="sync" @ended="sync" @volumechange="sync" @error="failed = true" />
      <div v-if="media.kind === 'audio'" class="player-track">
        <Music2 :size="24" aria-hidden="true" />
        <span>{{ media.name || 'Аудиозапись' }}</span>
      </div>
      <div class="player-controls">
        <button type="button" class="player-play" :aria-label="playing ? 'Пауза' : 'Воспроизвести'" @click="toggle"><Pause v-if="playing" :size="19" /><Play v-else :size="19" /></button>
        <div class="player-timeline">
          <input type="range" min="0" :max="duration || 1" step="0.1" :value="elapsed" :disabled="!duration" aria-label="Перемотка" @input="seek">
          <div class="player-times"><span>{{ format(elapsed) }}</span><span>{{ format(duration) }}</span></div>
        </div>
        <button type="button" :aria-label="silent ? 'Включить звук' : 'Выключить звук'" @click="toggleMute"><VolumeX v-if="silent" :size="18" /><Volume2 v-else :size="18" /></button>
        <input class="player-volume" type="range" min="0" max="1" step="0.05" :value="volume" aria-label="Громкость" @input="changeVolume">
        <button v-if="media.kind === 'video'" type="button" aria-label="Полноэкранный режим" @click="fullscreen"><Maximize :size="18" /></button>
      </div>
      <p v-if="failed" role="status" class="player-error">Не удалось воспроизвести файл. Проверьте формат и попробуйте снова.</p>
    </template>
  </div>
</template>

<style scoped>
.loventra-player{display:grid;gap:8px;min-width:0;background:var(--surface,#fff);border:1px solid var(--line,#eadce4);border-radius:16px;padding:10px;color:var(--ink,#483640);overflow:hidden}
.loventra-player video{width:100%;max-height:65dvh;object-fit:contain;background:#151316;border-radius:10px}
.player-track{display:flex;align-items:center;gap:10px;min-width:0;text-align:left;font-size:.88rem;font-weight:650;padding:4px 8px}
.player-track span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.player-controls{display:flex;align-items:center;gap:8px;min-width:0}
.player-controls button{display:grid;place-items:center;flex:none;width:36px;height:40px;border:0;border-radius:10px;color:inherit;background:transparent;cursor:pointer}
.player-controls .player-play{background:var(--brand-primary,#a7466d);color:white;width:44px;height:44px}
.player-timeline{display:grid;gap:3px;flex:1;min-width:0}
.player-controls input{accent-color:var(--brand-primary,#a7466d);min-width:0;margin:0;cursor:pointer}
.player-times{display:flex;justify-content:space-between;font-size:.72rem;font-variant-numeric:tabular-nums;color:var(--muted,#756570)}
.player-volume{width:54px}
.player-error{font-size:.78rem;color:var(--muted,#756570)}
.loventra-player:fullscreen{background:#151316;color:white;align-content:center}
.loventra-player:fullscreen video{max-height:85dvh}
@media(max-width:480px){.player-volume{display:none}.player-controls{gap:4px}}
</style>
