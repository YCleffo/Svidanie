<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage } from '#shared/types/admin'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import { paymentLabels, paymentModeLabels, rubles, paymentAmount, type AdminOrder, type PaymentConfig, type StarsConfig } from '#shared/types/payments'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Заказы' })
const config = ref<PaymentConfig | null>(null)
const rows = ref<AdminOrder[]>([])
const total = ref(0)
const offset = ref(0)
const pageSize = ref(15)
const filter = ref('')
const modeFilter = ref('')
const busy = ref(false)
const loading = ref(false)
const loadError = ref('')
const ordersLoading = ref(false)
const ordersError = ref('')
const ordersLoaded = ref(false)
const error = ref('')
const success = ref('')
const recoveryTarget = ref<AdminOrder | null>(null)
const recoveryOpen = ref(false)
const recoveryId = ref('')
const recoveryError = ref('')
const recoveryValid = computed(() => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(recoveryId.value.trim()))
function showRecovery(row: AdminOrder) { recoveryTarget.value = row; recoveryId.value = row.provider_id ?? ''; recoveryError.value = ''; recoveryOpen.value = true }
async function recoverPayment() {
  const row = recoveryTarget.value
  if (!row || busy.value || !recoveryValid.value) return
  busy.value = true; recoveryError.value = ''; error.value = ''; success.value = ''
  try {
    const result = await $fetch<AdminOrder>('/api/admin/finance/orders/' + row.id + '/recover', { method: 'POST', body: { provider_id: recoveryId.value.trim(), confirm: true }, retry: 0, timeout: 25000 })
    recoveryOpen.value = false; await loadOrders(); success.value = 'Платёж сверен: ' + paymentLabels[result.status]
  } catch { recoveryError.value = 'Не удалось сверить платёж. Проверьте ID в кабинете ЮKassa, сумму, магазин и статус заказа. Новый платёж не создавался.' }
  finally { busy.value = false }
}
const target = ref<AdminOrder | null>(null)
const confirmRefund = ref(false)
const refunds = ref<Record<string, number>>({})
const stars = ref<StarsConfig | null>(null)
const starsTarget = ref<AdminOrder | null>(null)
const confirmStarsRefund = ref(false)
async function refundStars(row: AdminOrder) {
  if (busy.value || !stars.value?.refunds_available) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const result = await $fetch<{ status: string, refunded_xtr: number }>('/api/admin/finance/orders/' + row.id + '/stars-refund', { method: 'POST', body: { confirm: true } })
    refunds.value[row.id] = result.refunded_xtr
    confirmStarsRefund.value = false
    await loadOrders()
    success.value = result.status === 'succeeded' ? 'Возврат Stars подтверждён.' : 'Возврат требует ручной сверки.'
  } catch { error.value = 'Возврат не подтверждён. Проверьте финансовый журнал и историю Telegram. Повторная выплата не выполняется автоматически.' }
  finally { busy.value = false }
}
async function reconcile(row: AdminOrder, refund = false) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const result = await $fetch<{ refunded_minor: number }>('/api/admin/finance/orders/' + row.id + (refund ? '/refund' : '/reconcile'), { method: 'POST', ...(refund ? { body: { confirm: true } } : {}) })
    refunds.value[row.id] = result.refunded_minor
    confirmRefund.value = false
    await loadOrders()
    success.value = refund ? 'Тестовый возврат зарегистрирован.' : 'Сверка завершена.'
  } catch { error.value = 'Операция не выполнена. Проверьте режим платежей и статус заказа.' }
  finally { busy.value = false }
}
async function loadOrders() {
  if (ordersLoading.value) return
  ordersLoading.value = true
  ordersError.value = ''
  try {
    const result = await $fetch<AdminPage<AdminOrder>>('/api/admin/payments', { query: { limit: pageSize.value, offset: offset.value, status: filter.value || undefined, payment_mode: modeFilter.value || undefined } })
    rows.value = result.items
    total.value = result.total
    ordersLoaded.value = true
  } catch { ordersError.value = 'Не удалось загрузить заказы.' }
  finally { ordersLoading.value = false }
}
async function refresh(id: string) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/payments/' + id + '/refresh', { method: 'POST' }); await loadOrders(); success.value = 'Статус проверен.' }
  catch { error.value = 'Не удалось проверить статус.' }
  finally { busy.value = false }
}

async function reloadAll() {
  if (loading.value || busy.value || ordersLoading.value) return
  loading.value = true; loadError.value = ''; error.value = ''
  try {
    const results = await Promise.allSettled([
      $fetch<PaymentConfig>('/api/payments/config'),
      $fetch<StarsConfig>('/api/payments/stars/config'),
      loadOrders(),
    ])
    config.value = results[0].status === 'fulfilled' ? results[0].value : null
    stars.value = results[1].status === 'fulfilled' ? results[1].value : null
    if (!config.value || !stars.value) loadError.value = 'Не удалось загрузить настройки оплаты.'
  } finally { loading.value = false }
}
onMounted(reloadAll)
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Заказы" :refresh="reloadAll" :refreshing="loading || ordersLoading" :refresh-disabled="busy" />
    <BaseNotice v-if="loadError" kind="error">{{ loadError }}</BaseNotice>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <div class="analytics-toolbar">
        <label class="field">Статус<select v-model="filter" class="ui-input" :disabled="busy || loading || ordersLoading" @change="offset = 0; loadOrders()"><option value="">Все</option><option v-for="(label, value) in paymentLabels" :key="value" :value="value">{{ label }}</option></select></label>
        <label class="field">Режим<select v-model="modeFilter" class="ui-input" :disabled="busy || loading || ordersLoading" @change="offset = 0; loadOrders()"><option value="">Все</option><option value="telegram_stars">Telegram Stars</option><option value="yookassa_live">Реальные</option><option value="yookassa_test">Архив ЮKassa</option><option value="mock">Имитация</option></select></label>
      </div>
      <p v-if="ordersLoading" role="status">Загрузка заказов…</p>
      <BaseNotice v-if="ordersError" kind="error">{{ ordersError }}</BaseNotice>
      <BaseButton v-if="ordersError" variant="secondary" :disabled="busy || loading || ordersLoading" @click="loadOrders">Повторить загрузку заказов</BaseButton>
      <template v-if="ordersLoaded && !ordersError">
      <p>Всего: {{ total }}</p><p v-if="!ordersLoading && !rows.length">Заказов пока нет.</p>
      <article v-for="row in rows" :key="row.id" class="admin-record order-record"><div><strong>{{ row.label }} · {{ paymentAmount(row.amount_minor, row.mode) }} · {{ paymentLabels[row.status] }}</strong><small>{{ paymentModeLabels[row.mode] }} · {{ row.id }}</small><small v-if="row.benefits_revoked">Полный возврат</small><small v-if="row.provider_id">ЮKassa ID: {{ row.provider_id }}</small></div><BaseButton v-if="row.mode === 'yookassa_live' && ['creating','pending','review'].includes(row.status) && !row.provider_id" variant="secondary" :disabled="busy" @click="showRecovery(row)">Восстановить платёж</BaseButton><BaseButton v-if="['creating','pending'].includes(row.status)" variant="secondary" :disabled="busy" @click="refresh(row.id)">Проверить статус</BaseButton><div v-if="['succeeded','review'].includes(row.status)" class="ui-action-group"><small v-if="refunds[row.id] !== undefined" class="ui-action-meta">Возвращено: {{ paymentAmount(refunds[row.id]!, row.mode) }}</small><BaseButton variant="secondary" :disabled="busy" @click="reconcile(row)">Сверить</BaseButton><BaseButton v-if="row.mode === 'telegram_stars' && stars?.refunds_available && !row.benefits_revoked && refunds[row.id] !== row.amount_minor" variant="secondary" :disabled="busy" @click="starsTarget = row; confirmStarsRefund = true">Вернуть Stars</BaseButton><BaseButton v-if="config?.mode === 'mock' && row.mode === 'mock' && row.status === 'succeeded' && refunds[row.id] !== row.amount_minor" variant="secondary" :disabled="busy" @click="target = row; confirmRefund = true">Тестовый возврат</BaseButton></div></article>
      <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="busy || loading || ordersLoading" label="Страницы заказов" @change="offset = $event.offset; pageSize = $event.limit; loadOrders()" />
      </template>
    </section>
    <BaseDialog v-model="recoveryOpen" title="Восстановить платёж ЮKassa" :close-disabled="busy">
      <p>Укажите ID уже существующего платежа из кабинета ЮKassa. Система проверит сумму, магазин и соответствие заказу. Новый платёж и возврат не создаются.</p>
      <BaseField v-model="recoveryId" label="ID платежа ЮKassa" :max-length="36" :disabled="busy" />
      <BaseNotice v-if="recoveryError" kind="error">{{ recoveryError }}</BaseNotice>
      <BaseButton :loading="busy" :disabled="!recoveryValid" block @click="recoverPayment">Сверить и восстановить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" block @click="recoveryOpen = false">Отмена</BaseButton>
    </BaseDialog>
    <BaseDialog v-model="confirmStarsRefund" title="Возврат Telegram Stars"><p v-if="starsTarget">Вернуть {{ paymentAmount(starsTarget.amount_minor, starsTarget.mode) }} покупателю? Оплаченные права будут отменены после подтверждения Telegram.</p><BaseButton :disabled="busy || !starsTarget" @click="starsTarget && refundStars(starsTarget)">Подтвердить возврат Stars</BaseButton><BaseButton variant="secondary" @click="confirmStarsRefund = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="confirmRefund" title="Тестовый возврат"><p v-if="target">Вернуть {{ rubles(target.amount_minor) }} в тестовом журнале и отменить оплаченные права по этому заказу? Реальные деньги не списываются.</p><BaseButton :disabled="busy || !target" @click="target && reconcile(target, true)">Подтвердить тестовый возврат</BaseButton><BaseButton variant="secondary" @click="confirmRefund = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
