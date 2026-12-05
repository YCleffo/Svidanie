<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Очереди и безопасность' })
interface Receipt { id: string, kind: string, currency: string, amount: number, status: string, attempts: number, reason: string | null, created_at: string }
interface Queues { receipts: Record<string, number>, notifications: Record<string, number>, review: Receipt[] }
const data = ref<Queues | null>(null)
const busy = ref(false)
const error = ref('')
const states: Record<string, string> = { pending: 'Ожидают', processed: 'Обработаны', review: 'На проверке', sent: 'Отправлены', skipped: 'Пропущены', failed: 'Ошибки', forbidden: 'Запрещены получателем' }
const reasons: Record<string, string> = { conflicting_receipt: 'Расхождение данных', receipt_mismatch: 'Не совпадает с заказом', benefits_not_delivered: 'Права не начислены', temporary_failure: 'Временный сбой', awaiting_capture: 'Ожидается поступление' }
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { data.value = await $fetch<Queues>('/api/admin/operations/queues') }
  catch { error.value = 'Не удалось загрузить очереди.' }
  finally { busy.value = false }
}
async function retry(row: Receipt) {
  if (busy.value || !window.confirm('Повторить обработку сохранённого события? Нового списания не будет.')) return
  busy.value = true; error.value = ''
  try {
    await $fetch('/api/admin/operations/receipts/' + row.id + '/retry', { method: 'POST' })
    data.value = await $fetch<Queues>('/api/admin/operations/queues')
  } catch { error.value = 'Не удалось повторить обработку.' }
  finally { busy.value = false }
}
onMounted(load)
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Очереди и безопасность" description="Состояние обработки платежей и уведомлений Telegram."><template #actions><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template></AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <template v-if="data">
      <section class="editor-panel editor-content"><h2>Платёжные события</h2><div class="admin-metrics"><article v-for="key in ['pending','processed','review']" :key="key" class="admin-metric"><span>{{ states[key] }}</span><strong>{{ data.receipts[key] ?? 0 }}</strong></article></div></section>
      <section class="editor-panel editor-content"><h2>Уведомления</h2><div class="admin-metrics"><article v-for="key in ['pending','sent','skipped','failed','forbidden']" :key="key" class="admin-metric"><span>{{ states[key] }}</span><strong>{{ data.notifications[key] ?? 0 }}</strong></article></div></section>
      <section class="editor-panel editor-content"><h2>Требуют проверки</h2><p v-if="!data.review.length">Нет событий на проверке.</p><article v-for="row in data.review" :key="row.id" class="admin-record"><div><strong>{{ row.kind === 'payment' ? 'Поступление' : 'Возврат' }} · {{ row.amount }} {{ row.currency }}</strong><small>{{ reasons[row.reason ?? ''] ?? 'Ручная проверка' }} · попыток: {{ row.attempts }}</small><small>{{ row.id }}</small></div><BaseButton v-if="['temporary_failure','awaiting_capture'].includes(row.reason ?? '')" variant="secondary" :disabled="busy" @click="retry(row)">Повторить обработку</BaseButton></article></section>
    </template>
  </main>
</template>
