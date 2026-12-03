<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import type { ModerationQueue } from '#shared/types/community'
import { communityStatus } from '#shared/types/community'
definePageMeta({ layout: 'admin' })
const data = ref<ModerationQueue>({ reviews: [], partners: [] })
const offset = ref(0)
const error = ref('')
const busy = ref(false)
const loaded = ref(false)
async function load() {
  busy.value = true
  try { data.value = await $fetch('/api/admin/community', { query: { offset: offset.value } }); error.value = ''; loaded.value = true }
  catch { error.value = 'Не удалось загрузить заявки.' }
  finally { busy.value = false }
}
onMounted(load)
async function moderate(kind: 'review' | 'partner', id: string, status: 'approved' | 'rejected') {
  if (busy.value) return
  busy.value = true
  try { await $fetch('/api/admin/community/' + kind + '/' + id, { method: 'PATCH', body: { status } }); await load() }
  catch { error.value = 'Не удалось изменить статус.' }
  finally { busy.value = false }
}
</script>
<template>
  <section class="editor-content">
    <h1 class="auth-title">Отзывы и партнёры</h1>
    <p v-if="error" role="alert">{{ error }}</p>
    <BaseButton v-if="error" variant="secondary" :disabled="busy" @click="load">Повторить загрузку</BaseButton>
    <p v-if="busy" role="status">Загрузка заявок…</p>
    <h2>Отзывы клиентов</h2><p v-if="loaded && !busy && !error && !data.reviews.length">Отзывов пока нет.</p>
    <article v-for="row in data.reviews" :key="row.id" class="editor-panel editor-content"><strong>{{ row.alias }} · {{ row.rating }}/5 · {{ communityStatus[row.status] }}</strong><p>{{ row.body }}</p><div class="flex flex-wrap gap-2"><BaseButton :disabled="busy || !!error || row.status === 'approved'" @click="moderate('review',row.id,'approved')">Одобрить отзыв</BaseButton><BaseButton variant="secondary" :disabled="busy || !!error || row.status === 'rejected'" @click="moderate('review',row.id,'rejected')">Отклонить отзыв</BaseButton></div></article>
    <h2>Заявки партнёров</h2><p v-if="loaded && !busy && !error && !data.partners.length">Заявок пока нет.</p>
    <article v-for="row in data.partners" :key="row.id" class="editor-panel editor-content"><strong>{{ communityStatus[row.status] }}</strong><p>{{ row.description }}</p><p v-if="row.code">Код: {{ row.code }}</p><div class="flex flex-wrap gap-2"><BaseButton :disabled="busy || !!error || row.status === 'approved'" @click="moderate('partner',row.id,'approved')">Одобрить партнёра</BaseButton><BaseButton variant="secondary" :disabled="busy || !!error || row.status === 'rejected'" @click="moderate('partner',row.id,'rejected')">Отклонить партнёра</BaseButton></div></article>
    <div class="flex gap-2"><BaseButton variant="secondary" :disabled="busy || offset === 0" @click="offset -= 30; load()">Назад</BaseButton><BaseButton variant="secondary" :disabled="busy || (data.reviews.length < 30 && data.partners.length < 30)" @click="offset += 30; load()">Далее</BaseButton></div>
  </section>
</template>
