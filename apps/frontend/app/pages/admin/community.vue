<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import type { ModerationQueue, ModerationStatus } from '#shared/types/community'
import { communityStatus } from '#shared/types/community'
definePageMeta({ layout: 'admin' })
type ReviewFilter = ModerationStatus | 'all'
const filters: { key: ReviewFilter, label: string }[] = [
  { key: 'pending', label: 'На модерации' }, { key: 'approved', label: 'Одобренные' },
  { key: 'rejected', label: 'Отклонённые' }, { key: 'all', label: 'Все' },
]
const data = ref<ModerationQueue>({ reviews: [], partners: [], review_counts: { pending: 0, approved: 0, rejected: 0 }, reviews_more: false, partners_more: false })
const filter = ref<ReviewFilter>('pending')
const reviewOffset = ref(0)
const partnerOffset = ref(0)
const reviewSize = ref(15)
const partnerSize = ref(15)
const reviewTotal = computed(() => filter.value === 'all' ? Object.values(data.value.review_counts).reduce((a,b) => a+b, 0) : data.value.review_counts[filter.value])
const partnerTotal = computed(() => data.value.partners_total ?? partnerOffset.value + data.value.partners.length + Number(data.value.partners_more))
const error = ref('')
const busy = ref(false)
const loaded = ref(false)
const notice = ref('')
async function load() {
  busy.value = true
  try {
    const query = { review_status: filter.value, review_offset: reviewOffset.value, partner_offset: partnerOffset.value, review_limit: reviewSize.value, partner_limit: partnerSize.value }
    data.value = await $fetch<ModerationQueue>('/api/admin/community', { query })
    if (!data.value.reviews.length && reviewOffset.value > 0) {
      reviewOffset.value = Math.max(0, reviewOffset.value - reviewSize.value)
      data.value = await $fetch<ModerationQueue>('/api/admin/community', { query: { ...query, review_offset: reviewOffset.value } })
    }
    error.value = ''; loaded.value = true
  } catch { error.value = 'Не удалось загрузить заявки.' }
  finally { busy.value = false }
}
function choose(value: ReviewFilter) {
  if (busy.value || value === filter.value) return
  filter.value = value; reviewOffset.value = 0; notice.value = ''; void load()
}
onMounted(load)
async function moderate(kind: 'review' | 'partner', id: string, status: 'approved' | 'rejected') {
  if (busy.value) return
  busy.value = true; notice.value = ''
  try {
    await $fetch('/api/admin/community/' + kind + '/' + id, { method: 'PATCH', body: { status } })
    notice.value = kind === 'review' ? (status === 'approved' ? 'Отзыв одобрен.' : 'Отзыв отклонён и скрыт с сайта.') : 'Статус заявки изменён.'
    await load()
  } catch { error.value = 'Не удалось изменить статус.' }
  finally { busy.value = false }
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Отзывы и партнёры" description="Новые и изменённые отзывы публикуются только после одобрения."><template #actions><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template></AdminPageHeader>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="notice" role="status">{{ notice }}</p>
    <p v-if="busy" role="status">Загрузка заявок…</p>
    <section class="editor-panel editor-content">
    <h2>Отзывы клиентов</h2>
    <div class="review-filters" aria-label="Фильтр отзывов">
      <BaseButton v-for="item in filters" :key="item.key" :variant="filter === item.key ? 'primary' : 'secondary'" :aria-pressed="filter === item.key" :disabled="busy" @click="choose(item.key)">{{ item.label }} ({{ item.key === 'all' ? Object.values(data.review_counts).reduce((a,b) => a+b, 0) : data.review_counts[item.key] }})</BaseButton>
    </div>
    <p v-if="loaded && !busy && !error && !data.reviews.length">{{ filter === 'pending' ? 'Нет отзывов на модерации.' : 'Нет отзывов с выбранным статусом.' }}</p>
    <article v-for="row in data.reviews" :key="row.id" class="editor-panel editor-content">
      <strong>{{ row.alias }} · {{ row.rating }}/5 · {{ communityStatus[row.status] }}</strong><p class="review-text">{{ row.body }}</p>
      <div class="flex flex-wrap gap-2"><BaseButton :disabled="busy || !!error || row.status === 'approved'" @click="moderate('review',row.id,'approved')">Одобрить отзыв</BaseButton><BaseButton variant="secondary" :disabled="busy || !!error || row.status === 'rejected'" @click="moderate('review',row.id,'rejected')">Отклонить отзыв</BaseButton></div>
    </article>
    <BasePagination :total="reviewTotal" :offset="reviewOffset" :limit="reviewSize" :disabled="busy || !!error" label="Страницы отзывов" @change="reviewOffset = $event.offset; reviewSize = $event.limit; load()" />
    </section>
    <section class="editor-panel editor-content">
    <h2>Заявки партнёров</h2><p v-if="loaded && !busy && !error && !data.partners.length">Заявок пока нет.</p>
    <article v-for="row in data.partners" :key="row.id" class="editor-panel editor-content"><strong>{{ communityStatus[row.status] }}</strong><p>{{ row.description }}</p><p v-if="row.code">Код: {{ row.code }}</p><div class="flex flex-wrap gap-2"><BaseButton :disabled="busy || !!error || row.status === 'approved'" @click="moderate('partner',row.id,'approved')">Одобрить партнёра</BaseButton><BaseButton variant="secondary" :disabled="busy || !!error || row.status === 'rejected'" @click="moderate('partner',row.id,'rejected')">Отклонить партнёра</BaseButton></div></article>
    <BasePagination :total="partnerTotal" :offset="partnerOffset" :limit="partnerSize" :disabled="busy || !!error" label="Страницы партнёров" @change="partnerOffset = $event.offset; partnerSize = $event.limit; load()" />
    </section>
  </main>
</template>
<style scoped>
.review-filters{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}.review-text{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:650px){.review-filters{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>
