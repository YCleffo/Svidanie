<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage } from '#shared/types/admin'
import { paymentAmount, paymentModeLabels, type PaymentMode } from '#shared/types/payments'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Финансовый журнал' })
const journalLoading = ref(false)
const journalError = ref('')
const journalLoaded = ref(false)
interface FinanceEvent { id: string, order_id: string, kind: 'capture' | 'refund', mode: PaymentMode, amount_minor: number, cumulative_minor: number, source: string, created_at: string }
const journal = ref<AdminPage<FinanceEvent>>({ items: [], total: 0 })
const journalOffset = ref(0)
const journalSize = ref(15)
async function loadJournal() {
  if (journalLoading.value) return
  journalLoading.value = true
  journalError.value = ''
  try {
    journal.value = await $fetch('/api/admin/finance/events', { query: { limit: journalSize.value, offset: journalOffset.value } })
    journalLoaded.value = true
  } catch { journalError.value = 'Не удалось загрузить финансовый журнал.' }
  finally { journalLoading.value = false }
}
onMounted(loadJournal)
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Финансовый журнал" :refresh="loadJournal" :refreshing="journalLoading" />
    <section class="editor-panel editor-content">
      <p v-if="journalLoading" role="status">Загрузка финансового журнала…</p>
      <BaseNotice v-if="journalError" kind="error">{{ journalError }}</BaseNotice>
      <BaseButton v-if="journalError" variant="secondary" :disabled="journalLoading" @click="loadJournal">Повторить загрузку журнала</BaseButton>
      <template v-if="journalLoaded && !journalError">
      <p>Всего: {{ journal.total }}</p>
      <p v-if="!journalLoading && !journal.items.length">Операций пока нет.</p>
      <article v-for="event in journal.items" :key="event.id" class="admin-record"><div><strong>{{ event.kind === 'capture' ? 'Поступление' : 'Возврат' }} · {{ paymentAmount(event.amount_minor, event.mode) }}</strong><small>{{ paymentModeLabels[event.mode] ?? event.mode }} · {{ event.source }} · {{ new Date(event.created_at).toLocaleString('ru-RU') }}</small><small>{{ event.order_id }}</small></div></article>
      <BasePagination :total="journal.total" :offset="journalOffset" :limit="journalSize" :disabled="journalLoading" label="Страницы журнала" @change="journalOffset = $event.offset; journalSize = $event.limit; loadJournal()" />
      </template>
    </section>
  </main>
</template>
