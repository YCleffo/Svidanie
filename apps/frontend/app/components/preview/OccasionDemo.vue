<script setup lang="ts">
import { Play } from '@lucide/vue'
import { defaultLandingVideos, type LandingVideoKind } from '#shared/types/branding'
const { branding } = useBranding()

const props = defineProps<{ kind: 'heart' | 'gift' | 'flower' }>()
const paused = useState('ambient-disabled', () => false)
const video = useTemplateRef<HTMLVideoElement>('video')
const frame = useTemplateRef<HTMLButtonElement>('frame')
const playing = ref(false)
const failed = ref(false)
const inView = ref(false)
const visible = ref(true)
const reduced = ref(false)
const manualPause = ref(false)
const manualPlay = ref(false)
const blocked = ref(false)
const demos = {
  heart: { id: 'meeting', title: 'Как выглядит приглашение на свидание', text: 'Открытие, личное послание, согласие и выбор деталей встречи.' },
  gift: { id: 'birthday', title: 'Как выглядит поздравление с днём рождения', text: 'Открытие, тёплое поздравление и финальный экран.' },
  flower: { id: 'spring', title: 'Как выглядит открытка к 8 Марта', text: 'Открытие, весеннее послание и финальное пожелание.' },
}
const demo = computed(() => demos[props.kind])
const demoId = computed(() => demo.value.id as LandingVideoKind)
const source = computed(() => (branding.value.landingVideos ?? defaultLandingVideos())[demoId.value])
const poster = computed(() => source.value === defaultLandingVideos()[demoId.value] ? '/demos/' + demoId.value + '.webp' : undefined)
const shouldPlay = computed(() => inView.value && visible.value && !paused.value && !manualPause.value && (!reduced.value || manualPlay.value))
let attempt = 0
let observer: IntersectionObserver | undefined
let preference: MediaQueryList | undefined

async function syncPlayback() {
  const element = video.value
  const id = ++attempt
  if (!element) return
  if (!shouldPlay.value || failed.value) { element.pause(); return }
  element.muted = true
  try {
    await element.play()
    if (!shouldPlay.value || video.value !== element) element.pause()
    if (id === attempt) blocked.value = false
  } catch (error) {
    if (id === attempt && shouldPlay.value && !(error instanceof DOMException && error.name === 'AbortError')) blocked.value = true
  }
}
function toggle() {
  if (failed.value) return
  if (playing.value) { manualPause.value = true; manualPlay.value = false }
  else {
    manualPause.value = false
    manualPlay.value = true
    blocked.value = false
    void syncPlayback()
  }
}
function visibility() { visible.value = !document.hidden }
function motionPreference() { reduced.value = preference?.matches ?? false; manualPlay.value = false }
watch([shouldPlay, video], () => { void syncPlayback() }, { flush: 'post' })
watch([() => props.kind, source], () => {
  video.value?.pause()
  playing.value = false
  failed.value = false
  blocked.value = false
  manualPause.value = false
  manualPlay.value = false
})
onMounted(() => {
  visibility()
  preference = window.matchMedia('(prefers-reduced-motion: reduce)')
  motionPreference()
  preference.addEventListener('change', motionPreference)
  document.addEventListener('visibilitychange', visibility)
  if ('IntersectionObserver' in window) {
    observer = new IntersectionObserver(entries => {
      inView.value = entries.some(entry => entry.isIntersecting && entry.intersectionRatio >= .45)
    }, { threshold: [0, .45] })
    if (frame.value) observer.observe(frame.value)
  } else inView.value = true
})
watch(frame, (current, previous) => {
  if (previous) observer?.unobserve(previous)
  inView.value = !observer && !!current
  if (current) observer?.observe(current)
}, { flush: 'post' })
onBeforeUnmount(() => {
  ++attempt
  observer?.disconnect()
  preference?.removeEventListener('change', motionPreference)
  document.removeEventListener('visibilitychange', visibility)
  video.value?.pause()
})
</script>
<template>
  <section v-if="source" class="occasion-demo" aria-labelledby="occasion-demo-title">
    <div class="demo-copy">
      <p class="demo-eyebrow">Маленькое кино</p>
      <h2 id="occasion-demo-title">{{ demo.title }}</h2>
      <p>{{ demo.text }}</p>
    </div>
    <div class="demo-film">
      <button ref="frame" class="demo-frame" type="button" :disabled="failed || paused" :aria-label="playing ? 'Приостановить демонстрацию' : 'Воспроизвести демонстрацию'" @click="toggle">
        <video :key="source" ref="video" muted loop playsinline preload="none" disablepictureinpicture disableremoteplayback :poster="poster" :src="source" aria-hidden="true" @play="playing = true" @pause="playing = false" @error="failed = true" />
        <span v-if="!failed && !playing && !paused && (manualPause || reduced || blocked)" class="film-play" aria-hidden="true"><Play :size="22" fill="currentColor" /></span>
      </button>
      <p v-if="failed" class="film-caption" role="status">Видео недоступно. Попробуйте интерактивный предпросмотр в конструкторе.</p>
    </div>
  </section>
</template>
<style scoped>
.occasion-demo{max-width:850px;margin:24px auto;display:grid;grid-template-columns:1fr minmax(0,340px);align-items:center;gap:clamp(24px,6vw,80px);padding:36px 0}
.demo-copy{display:grid;gap:14px}.demo-copy h2{font-size:clamp(1.8rem,3.8vw,2.65rem);font-weight:800;line-height:1.12;letter-spacing:-.035em}.demo-copy>p{color:var(--occasion-ink,#625563);line-height:1.6}.demo-copy .demo-eyebrow{color:var(--occasion-accent,#b33268);font-size:.83rem;font-weight:750}
.demo-film{display:grid;justify-items:center;gap:10px;min-width:0}
.demo-frame{position:relative;display:block;width:100%;max-width:340px;aspect-ratio:9/16;overflow:hidden;border-radius:28px;background:var(--occasion-soft,#f4eef2);box-shadow:0 14px 40px color-mix(in srgb,var(--occasion-accent) 10%,transparent)}
.demo-frame:disabled{opacity:1;cursor:default}
.demo-frame video{display:block;width:100%;height:100%;object-fit:contain;pointer-events:none}
.film-play{position:absolute;inset:50% auto auto 50%;translate:-50% -50%;display:grid;place-items:center;width:56px;height:56px;border-radius:50%;background:var(--occasion-accent,#a43b54);color:white;box-shadow:0 4px 18px #30252a20}
.film-caption{font-size:.8rem;color:var(--occasion-ink,#675b66)}
@media(max-width:700px){.occasion-demo{grid-template-columns:1fr;text-align:center;gap:20px}.demo-copy{max-width:440px;margin:auto}.demo-frame{max-width:280px}}
</style>
