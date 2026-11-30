<script setup lang="ts">
import type { PublicReview } from '#shared/types/community'
const { data: reviews } = await useFetch<PublicReview[]>('/api/reviews', { server: false, default: () => [] })
const cursor = ref(0)
const current = computed(() => reviews.value?.[cursor.value])
function move(by: number) {
  const count = reviews.value?.length ?? 0
  if (count) cursor.value = (cursor.value + by + count) % count
}
</script>
<template>
  <section v-if="current" class="reviews-section" aria-labelledby="reviews-title">
    <h2 id="reviews-title">Тёплые слова <em>от клиентов</em></h2>
    <div class="review-card">
      <p class="review-stars" :aria-label="'Оценка ' + current.rating + ' из 5'">{{ '★'.repeat(current.rating) }}{{ '☆'.repeat(5-current.rating) }}</p>
      <p class="review-body">{{ current.body }}</p><strong>{{ current.alias }}</strong><small>Подтверждённая покупка</small>
      <div v-if="(reviews?.length ?? 0) > 1" class="review-controls"><button type="button" aria-label="Предыдущий отзыв" @click="move(-1)">←</button><span>{{ cursor + 1 }} / {{ reviews?.length }}</span><button type="button" aria-label="Следующий отзыв" @click="move(1)">→</button></div>
    </div>
    <NuxtLink to="/account" class="review-link">Оставить отзыв в личном кабинете</NuxtLink>
  </section>
</template>
<style scoped>
.reviews-section{max-width:740px;margin:auto;text-align:center;padding:50px 0;color:#776673}.reviews-section h2{font-size:clamp(1.9rem,4vw,2.7rem);font-weight:800;line-height:1.12;letter-spacing:-.045em;color:#30252a;margin-bottom:24px}.reviews-section em{display:block;color:var(--occasion-accent,#b33268);font-style:normal}.review-card{padding:24px;background:white;border-radius:24px;box-shadow:0 6px 30px #4522390b;display:grid;gap:12px}.review-stars{color:#b78227;font-size:1.4rem;letter-spacing:.15em}.review-body{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}.review-card small{font-size:.75rem}.review-controls{display:flex;gap:20px;align-items:center;justify-content:center}.review-controls button{background:var(--occasion-soft,#fae8ee);color:var(--occasion-accent,#a8295e);border-radius:999px;width:44px;height:44px}.review-link{display:inline-block;margin-top:18px;color:var(--occasion-accent,#a8295e);font-weight:650;font-size:.9rem}
</style>
