<script setup lang="ts">
const props = defineProps<{ kind: 'heart' | 'gift' | 'flower' }>()
const paused = useState('ambient-disabled', () => false)
const video = useTemplateRef<HTMLVideoElement>('video')
const playing = ref(false)
const failed = ref(false)
const demos = {
  heart: { id: 'meeting', title: 'Как выглядит приглашение на свидание', text: 'Открытие, личное послание, согласие и выбор деталей встречи.' },
  gift: { id: 'birthday', title: 'Как выглядит поздравление с днём рождения', text: 'Открытие, тёплое поздравление и финальный экран.' },
  flower: { id: 'spring', title: 'Как выглядит открытка к 8 Марта', text: 'Открытие, весеннее послание и финальное пожелание.' },
}
const demo = computed(() => demos[props.kind])
watch(() => props.kind, () => { video.value?.pause(); playing.value = false; failed.value = false })
watch(paused, value => { if (value) video.value?.pause() })
onMounted(() => { if (paused.value) video.value?.pause() })
</script>
<template>
  <section class="occasion-demo" aria-labelledby="occasion-demo-title">
    <div class="demo-copy">
      <p class="demo-eyebrow">Маленькое кино</p>
      <h2 id="occasion-demo-title">{{ demo.title }}</h2>
      <p>{{ demo.text }}</p>
      <p class="demo-note">Демонстрация настоящих экранов с примером послания. Без звука.</p>
    </div>
    <div class="demo-film">
      <video :key="demo.id" ref="video" controls playsinline preload="none" :poster="'/demos/' + demo.id + '.webp'" :aria-label="demo.title" @play="playing = true" @pause="playing = false" @ended="playing = false" @error="failed = true">
        <source :src="'/demos/' + demo.id + '.mp4'" type="video/mp4">
        Ваш браузер не поддерживает воспроизведение видео.
      </video>
      <p v-if="failed" role="status">Видео недоступно. Можно попробовать интерактивный предпросмотр в конструкторе.</p>
      <span v-else class="film-caption">{{ playing ? 'Идёт демонстрация' : 'Нажмите, чтобы посмотреть' }}</span>
    </div>
  </section>
</template>
<style scoped>
.occasion-demo{max-width:850px;margin:24px auto;display:grid;grid-template-columns:1fr minmax(0,340px);align-items:center;gap:clamp(24px,6vw,80px);padding:36px 0}
.demo-copy{display:grid;gap:14px}.demo-copy h2{font-size:clamp(1.8rem,3.8vw,2.65rem);font-weight:800;line-height:1.12;letter-spacing:-.035em}.demo-copy>p{color:#625563;line-height:1.6}.demo-copy .demo-eyebrow{color:var(--occasion-accent,#b33268);font-size:.83rem;font-weight:750}
.demo-film{display:grid;justify-items:center;gap:10px}.demo-film video{display:block;width:100%;max-width:340px;aspect-ratio:9/16;object-fit:contain;border-radius:28px;background:var(--occasion-soft,#f4eef2)}.film-caption{font-size:.8rem;color:#675b66}
@media(max-width:700px){.occasion-demo{grid-template-columns:1fr;text-align:center;gap:20px}.demo-copy{max-width:440px;margin:auto}.demo-film video{max-width:280px}}
</style>
