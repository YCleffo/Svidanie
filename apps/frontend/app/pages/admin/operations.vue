<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Очереди и безопасность' })
interface Receipt { id: string, kind: string, currency: string, amount: number, status: string, attempts: number, reason: string | null, created_at: string }
interface Queues { receipts: Record<string, number>, notifications: Record<string, number>, review: Receipt[] }
const data = ref<Queues | null>(null)
const offset = ref(0)
const pageSize = ref(15)
const busy = ref(false)
const error = ref('')
const retryTarget = ref<Receipt | null>(null)
const retryDialog = ref(false)
const states: Record<string, string> = { pending: 'Ожидают', processed: 'Обработаны', review: 'На проверке', sent: 'Отправлены', skipped: 'Пропущены', failed: 'Ошибки', forbidden: 'Запрещены получателем' }
const reasons: Record<string, string> = { conflicting_receipt: 'Расхождение данных', receipt_mismatch: 'Не совпадает с заказом', benefits_not_delivered: 'Права не начислены', temporary_failure: 'Временный сбой', awaiting_capture: 'Ожидается поступление' }
async function loadQueues() {
  const url = '/api/admin/operations/queues'
  const query = { offset: offset.value, limit: pageSize.value }
  let result = await $fetch<Queues>(url, { query })
  const total = result.receipts.review ?? 0
  if (offset.value > 0 && offset.value >= total) {
    offset.value = Math.max(0, Math.floor((total - 1) / pageSize.value) * pageSize.value)
    if (total) result = await $fetch<Queues>(url, { query: { ...query, offset: offset.value } })
  }
  data.value = result
}
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try { await loadQueues() }
  catch { error.value = 'Не удалось загрузить очереди.' }
  finally { busy.value = false }
}
async function retry() {
  if (!retryTarget.value || busy.value) return
  busy.value = true; error.value = ''
  try {
    await $fetch('/api/admin/operations/receipts/' + retryTarget.value.id + '/retry', { method: 'POST' })
    retryDialog.value = false; retryTarget.value = null
  } catch { error.value = 'Не удалось повторить обработку.' }
  finally { busy.value = false }
  if (!error.value) await load()
}
onMounted(load)
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Очереди и безопасность" description="Состояние обработки платежей и уведомлений Telegram."><template #actions><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template></AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseButton v-if="error && !data" variant="secondary" :disabled="busy" @click="load">Повторить загрузку</BaseButton>
    <p v-if="busy && !data" role="status">Загрузка очередей…</p>
    <template v-if="data">
      <section class="editor-panel editor-content"><h2>Платёжные события</h2><div class="admin-metrics"><article v-for="key in ['pending','processed','review']" :key="key" class="admin-metric"><span>{{ states[key] }}</span><strong>{{ data.receipts[key] ?? 0 }}</strong></article></div></section>
      <section class="editor-panel editor-content"><h2>Уведомления</h2><div class="admin-metrics"><article v-for="key in ['pending','sent','skipped','failed','forbidden']" :key="key" class="admin-metric"><span>{{ states[key] }}</span><strong>{{ data.notifications[key] ?? 0 }}</strong></article></div></section>
      <section class="editor-panel editor-content">
        <h2>Требуют проверки</h2>
        <p v-if="!busy && !error && !data.review.length">Нет событий на проверке.</p>
        <article v-for="row in data.review" :key="row.id" class="admin-record">
          <div><strong>{{ row.kind === 'payment' ? 'Поступление' : 'Возврат' }} · {{ row.amount }} {{ row.currency }}</strong><small>{{ reasons[row.reason ?? ''] ?? 'Ручная проверка' }} · попыток: {{ row.attempts }}</small><small>{{ row.id }}</small></div>
          <BaseButton v-if="['temporary_failure','awaiting_capture'].includes(row.reason ?? '')" variant="secondary" :disabled="busy || !!error" @click="retryTarget = row; retryDialog = true">Повторить обработку</BaseButton>
        </article>
        <BasePagination :total="data.receipts.review ?? 0" :offset="offset" :limit="pageSize" :disabled="busy || !!error" label="Страницы событий на проверке" @change="offset = $event.offset; pageSize = $event.limit; load()" />
      </section>
    </template>
    <BaseDialog v-model="retryDialog" title="Повторная обработка события" :close-disabled="busy">
      <p>Повторить обработку сохранённого события? Нового списания не будет.</p>
      <BaseButton :loading="busy" @click="retry">Подтвердить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="retryDialog = false">Отмена</BaseButton>
    </BaseDialog>
  </main>
</template>
