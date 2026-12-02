<script setup lang="ts">
import DecorativeBackground from './DecorativeBackground.vue'
import { Heart, Sparkles, Gift, Flower2 } from '@lucide/vue'
import type { LocalMedia } from '#shared/utils/media-preview'
import { previewTitle, type PreviewDraft } from '#shared/utils/invitation-preview'

const props = withDefaults(defineProps<{ draft: PreviewDraft, live?: boolean, backgroundMedia?: LocalMedia, active?: boolean }>(), { active: true, backgroundMedia: undefined })
const video = useTemplateRef<HTMLVideoElement>('backgroundVideo')
const paused = useState('ambient-disabled', () => false)
const reduced = ref(false)
let query: MediaQueryList | undefined
function updateMotion() { reduced.value = query?.matches ?? false }
onMounted(() => { query = window.matchMedia('(prefers-reduced-motion: reduce)'); updateMotion(); query.addEventListener('change', updateMotion) })
onBeforeUnmount(() => query?.removeEventListener('change', updateMotion))
watchEffect(() => {
  const el = video.value
  if (!el) return
  if (paused.value || reduced.value || props.active === false) el.pause()
  else void el.play().catch(() => {})
})
const symbol = computed(() => ({ heart: Heart, gift: Gift, flower: Flower2 })[props.draft.icon])
</script>

<template>
  <div :key="draft.templateId + ':' + draft.theme + ':' + draft.animation" class="invitation-card" :data-theme="draft.theme" :data-animation="draft.animation" :data-motif="draft.icon">
    <div v-if="backgroundMedia" class="card-media-background" aria-hidden="true">
      <img v-if="backgroundMedia.kind === 'image'" :src="backgroundMedia.url" alt="">
      <video v-else-if="backgroundMedia.kind === 'video'" :key="backgroundMedia.url" ref="backgroundVideo" :src="backgroundMedia.url" muted loop playsinline preload="metadata" />
    </div>
    <DecorativeBackground :config="draft.background" />
    <div class="card-ornaments" aria-hidden="true"><span v-for="index in 6" :key="index" /></div>
    <div class="card-decoration" aria-hidden="true"><Sparkles :size="24" /></div>
    <div class="envelope" aria-hidden="true">
      <div class="envelope-paper"><component :is="symbol" :size="42" :stroke-width="1.5" /></div>
      <div class="envelope-front" />
    </div>
    <p class="preview-kicker">Личное послание</p>
    <h2>{{ previewTitle(draft) }}</h2>
    <p class="preview-message">{{ draft.message.trim() || draft.defaultMessage }}</p>
    <span v-if="!live" class="preview-pill">Предпросмотр</span>
  </div>
</template>
<style scoped>
.card-media-background{position:absolute;inset:0;z-index:-2;overflow:hidden;pointer-events:none;border-radius:inherit}
.card-media-background img,.card-media-background video{display:block;width:100%;height:100%;object-fit:cover;opacity:.42}
.card-media-background::after{content:"";position:absolute;inset:0;background:color-mix(in srgb,var(--card-bg) 18%,transparent)}
</style>
