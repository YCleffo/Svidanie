<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import type { AdminPage } from '#shared/types/admin'
import { paymentLabels, rubles, paymentAmount, type AdminOrder, type PaymentConfig, type StarsConfig, type Tariff, type AddonTariff } from '#shared/types/payments'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Платежи' })
const config = ref<PaymentConfig | null>(null)
const tariff = ref<Tariff | null>(null)
const addons = ref<AddonTariff[]>([])
const tariffBaseline = ref('')
const addonBaseline = ref<Record<string, string>>({})
const tariffDirty = computed(() => !!tariff.value && JSON.stringify(tariff.value) !== tariffBaseline.value)
const addonDirty = (row: AddonTariff) => JSON.stringify(row) !== addonBaseline.value[row.product]
useUnsavedChanges(() => tariffDirty.value || addons.value.some(addonDirty))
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
const journalLoading = ref(false)
const journalError = ref('')
const journalLoaded = ref(false)
const error = ref('')
const success = ref('')
const orderSwitchDescription = 'Выключите и сохраните тариф, чтобы остановить новые заказы. Уже созданные заказы сохранятся.'
interface FinanceEvent { id: string, order_id: string, kind: 'capture' | 'refund', mode: string, amount_minor: number, cumulative_minor: number, source: string, created_at: string }
const journal = ref<AdminPage<FinanceEvent>>({ items: [], total: 0 })
const journalOffset = ref(0)
const journalSize = ref(15)
const target = ref<AdminOrder | null>(null)
const confirmRefund = ref(false)
const refunds = ref<Record<string, number>>({})
const providerRefund = ref<AdminOrder | null>(null)
const confirmProviderRefund = ref(false)
const stars = ref<StarsConfig | null>(null)
const starsTarget = ref<AdminOrder | null>(null)
const confirmStarsRefund = ref(false)
const providerRefunds = ref<Record<string, { status: string, refunded_minor: number }>>({})
const refundLabels: Record<string, string> = { creating: 'Создаётся', pending: 'Ожидает подтверждения', succeeded: 'Подтверждён', canceled: 'Отменён', review: 'Требуется ручная сверка' }
async function testProviderRefund(row: AdminOrder) {
  if (busy.value || !config.value?.test_refunds_available || row.mode !== 'yookassa_test') return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const result = await $fetch<{ status: string, refunded_minor: number }>('/api/admin/finance/orders/' + row.id + '/test-refund', { method: 'POST', body: { confirm: true } })
    providerRefunds.value[row.id] = result
    refunds.value[row.id] = result.refunded_minor
    confirmProviderRefund.value = false
    await loadJournal()
    success.value = 'Статус тестового возврата: ' + (refundLabels[result.status] ?? result.status)
  } catch { error.value = 'Возврат не подтверждён. Повторите проверку той же операции; новый возврат создан не будет.' }
  finally { busy.value = false }
}
async function refundStars(row: AdminOrder) {
  if (busy.value || !stars.value?.refunds_available) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const result = await $fetch<{ status: string, refunded_xtr: number }>('/api/admin/finance/orders/' + row.id + '/stars-refund', { method: 'POST', body: { confirm: true } })
    refunds.value[row.id] = result.refunded_xtr
    confirmStarsRefund.value = false
    await loadOrders(); await loadJournal()
    success.value = result.status === 'succeeded' ? 'Возврат Stars подтверждён.' : 'Возврат требует ручной сверки.'
  } catch { error.value = 'Возврат не подтверждён. Проверьте финансовый журнал и историю Telegram. Повторная выплата не выполняется автоматически.' }
  finally { busy.value = false }
}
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
async function reconcile(row: AdminOrder, refund = false) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const result = await $fetch<{ refunded_minor: number }>('/api/admin/finance/orders/' + row.id + (refund ? '/refund' : '/reconcile'), { method: 'POST', ...(refund ? { body: { confirm: true } } : {}) })
    refunds.value[row.id] = result.refunded_minor
    confirmRefund.value = false
    await loadJournal()
    success.value = refund ? 'Тестовый возврат зарегистрирован.' : 'Сверка завершена.'
  } catch { error.value = 'Операция не выполнена. Проверьте режим платежей и статус заказа.' }
  finally { busy.value = false }
}
async function load(savedProduct?: string) {
  config.value = await $fetch('/api/payments/config')
  stars.value = await $fetch<StarsConfig>('/api/payments/stars/config')
  if (!tariffDirty.value || savedProduct === 'publication') {
    tariff.value = { ...config.value!.tariff }
    tariffBaseline.value = JSON.stringify(tariff.value)
  }
  const current = new Map(addons.value.map(row => [row.product, row]))
  addons.value = config.value!.addons.map(row => {
    const existing = current.get(row.product)
    if (existing && row.product !== savedProduct && addonDirty(existing)) return existing
    addonBaseline.value[row.product] = JSON.stringify(row)
    return { ...row }
  })
  await Promise.all([loadOrders(), loadJournal()])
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
async function reloadAll() {
  if (loading.value || busy.value) return
  loading.value = true; loadError.value = ''; error.value = ''
  try { await load() }
  catch { loadError.value = 'Не удалось загрузить платежи.' }
  finally { loading.value = false }
}
onMounted(reloadAll)
async function save() {
  if (!tariff.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/payments/tariff', { method: 'PUT', body: tariff.value }); await load('publication'); success.value = 'Тариф сохранён.' }
  catch { error.value = 'Не удалось сохранить тариф. Проверьте сумму и версию.' }
  finally { busy.value = false }
}
async function saveAddon(row: AddonTariff) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const { label, amount_minor, enabled, revision } = row
    await $fetch('/api/admin/payments/addons/' + row.product, { method: 'PUT', body: { label, amount_minor, enabled, revision } })
    await load(row.product); success.value = 'Дополнительный тариф сохранён.'
  } catch { error.value = 'Не удалось сохранить тариф. Проверьте сумму и версию.' }
  finally { busy.value = false }
}
async function refresh(id: string) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/payments/' + id + '/refresh', { method: 'POST' }); await load(); success.value = 'Статус проверен.' }
  catch { error.value = 'Не удалось проверить статус.' }
  finally { busy.value = false }
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Платежи" description="Тариф и журнал заказов. Секретные ключи не хранятся в интерфейсе.">
      <template #actions><BaseButton icon-only variant="secondary" :loading="loading" :disabled="busy" aria-label="Обновить" title="Обновить" @click="reloadAll"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template>
    </AdminPageHeader>
    <BaseNotice v-if="loadError" kind="error">{{ loadError }}</BaseNotice>
    <BaseButton v-if="loadError" variant="secondary" :disabled="loading || busy" @click="reloadAll">Повторить загрузку</BaseButton>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="loading && !config" role="status">Загрузка платежей…</p>
    <section v-if="config && tariff" class="editor-panel editor-content">
      <h2>Тариф публикации</h2><p>Режим: {{ config.mode }} · {{ config.available ? 'Приём доступен' : 'Приём выключен' }}</p>
      <form class="editor-content" :inert="busy" @submit.prevent="save">
        <label class="field">Название тарифа<input v-model="tariff.label" class="ui-input" required maxlength="100" placeholder="Например, Публикация открытки"></label>
        <label class="field">Цена в копейках<input v-model.number="tariff.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input" placeholder="Например, 9900"></label>
        <p>{{ rubles(tariff.amount_minor) }}</p>
        <BaseSwitch v-model="tariff.enabled" label="Принимать новые заказы" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить тариф</BaseButton>
      </form>
    </section>
    <section class="editor-panel editor-content">
      <h2>Дополнительные тарифы</h2>
      <form v-for="row in addons" :key="row.product" class="editor-content" :inert="busy" @submit.prevent="saveAddon(row)">
        <p>{{ row.extension_days }} дней · {{ row.edit_credits }} правок</p>
        <label class="field">Название услуги<input v-model="row.label" class="ui-input" required maxlength="100" placeholder="Название услуги"></label>
        <label class="field">Стоимость услуги в копейках<input v-model.number="row.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input" placeholder="Например, 4900"></label>
        <p>{{ rubles(row.amount_minor) }}</p>
        <BaseSwitch v-model="row.enabled" label="Принимать новые заказы" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить дополнительный тариф</BaseButton>
      </form>
    </section>
    <section class="editor-panel editor-content">
      <h2>Заказы</h2>
      <div class="analytics-toolbar">
        <label class="field">Статус<select v-model="filter" class="ui-input" :disabled="busy || loading || ordersLoading" @change="offset = 0; loadOrders()"><option value="">Все</option><option v-for="(label, value) in paymentLabels" :key="value" :value="value">{{ label }}</option></select></label>
        <label class="field">Режим<select v-model="modeFilter" class="ui-input" :disabled="busy || loading || ordersLoading" @change="offset = 0; loadOrders()"><option value="">Все</option><option value="telegram_stars">Telegram Stars</option><option value="yookassa_live">Реальные</option><option value="yookassa_test">ЮKassa тест</option><option value="mock">Имитация</option></select></label>
      </div>
      <p v-if="ordersLoading" role="status">Загрузка заказов…</p>
      <BaseNotice v-if="ordersError" kind="error">{{ ordersError }}</BaseNotice>
      <BaseButton v-if="ordersError" variant="secondary" :disabled="busy || loading || ordersLoading" @click="loadOrders">Повторить загрузку заказов</BaseButton>
      <template v-if="ordersLoaded && !ordersError">
      <p>Всего: {{ total }}</p><p v-if="!ordersLoading && !rows.length">Заказов пока нет.</p>
      <article v-for="row in rows" :key="row.id" class="admin-record"><div><strong>{{ row.label }} · {{ paymentAmount(row.amount_minor, row.mode) }} · {{ paymentLabels[row.status] }}</strong><small>{{ row.mode }} · {{ row.id }}</small><small v-if="row.provider_id">ЮKassa ID: {{ row.provider_id }}</small></div><BaseButton v-if="['creating','pending'].includes(row.status)" variant="secondary" :disabled="busy" @click="refresh(row.id)">Проверить статус</BaseButton><div v-if="['succeeded','review'].includes(row.status)" class="flex flex-wrap gap-2"><small v-if="refunds[row.id] !== undefined">Возвращено: {{ paymentAmount(refunds[row.id]!, row.mode) }}</small><BaseButton variant="secondary" :disabled="busy" @click="reconcile(row)">Сверить</BaseButton><BaseButton v-if="row.mode === 'telegram_stars' && stars?.refunds_available && !row.benefits_revoked && refunds[row.id] !== row.amount_minor" variant="secondary" :disabled="busy" @click="starsTarget = row; confirmStarsRefund = true">Вернуть Stars</BaseButton><BaseButton v-if="config?.mode === 'mock' && row.mode === 'mock' && row.status === 'succeeded' && refunds[row.id] !== row.amount_minor" variant="secondary" :disabled="busy" @click="target = row; confirmRefund = true">Тестовый возврат</BaseButton><small v-if="providerRefunds[row.id]">{{ refundLabels[providerRefunds[row.id]!.status] ?? providerRefunds[row.id]!.status }}</small><BaseButton v-if="config?.test_refunds_available && row.mode === 'yookassa_test' && row.status === 'succeeded'" variant="secondary" :disabled="busy" @click="providerRefund = row; confirmProviderRefund = true">{{ providerRefunds[row.id] ? 'Проверить тестовый возврат ЮKassa' : 'Тестовый возврат ЮKassa' }}</BaseButton></div></article>
      <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="busy || loading || ordersLoading" label="Страницы заказов" @change="offset = $event.offset; pageSize = $event.limit; loadOrders()" />
      </template>
    </section>
    <section class="editor-panel editor-content">
      <h2>Финансовый журнал</h2>
      <p>Подтверждённые поступления и возвраты. Возвраты Stars требуют отдельного разрешения на сервере и явного подтверждения.</p>
      <p v-if="journalLoading" role="status">Загрузка финансового журнала…</p>
      <BaseNotice v-if="journalError" kind="error">{{ journalError }}</BaseNotice>
      <BaseButton v-if="journalError" variant="secondary" :disabled="busy || loading || journalLoading" @click="loadJournal">Повторить загрузку журнала</BaseButton>
      <template v-if="journalLoaded && !journalError">
      <p>Всего: {{ journal.total }}</p>
      <p v-if="!journalLoading && !journal.items.length">Операций пока нет.</p>
      <article v-for="event in journal.items" :key="event.id" class="admin-record"><div><strong>{{ event.kind === 'capture' ? 'Поступление' : 'Возврат' }} · {{ paymentAmount(event.amount_minor, event.mode) }}</strong><small>{{ event.mode }} · {{ event.source }} · {{ new Date(event.created_at).toLocaleString('ru-RU') }}</small><small>{{ event.order_id }}</small></div></article>
      <BasePagination :total="journal.total" :offset="journalOffset" :limit="journalSize" :disabled="busy || loading || journalLoading" label="Страницы журнала" @change="journalOffset = $event.offset; journalSize = $event.limit; loadJournal()" />
      </template>
    </section>
    <BaseDialog v-model="confirmStarsRefund" title="Возврат Telegram Stars"><p v-if="starsTarget">Вернуть {{ paymentAmount(starsTarget.amount_minor, starsTarget.mode) }} покупателю? Оплаченные права будут отменены после подтверждения Telegram.</p><BaseButton :disabled="busy || !starsTarget" @click="starsTarget && refundStars(starsTarget)">Подтвердить возврат Stars</BaseButton><BaseButton variant="secondary" @click="confirmStarsRefund = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="confirmProviderRefund" title="Тестовый возврат ЮKassa"><p v-if="providerRefund">Запросить или проверить полный возврат {{ rubles(providerRefund.amount_minor) }} в тестовом магазине? Операция не затрагивает реальные деньги.</p><BaseButton :disabled="busy || !providerRefund" @click="providerRefund && testProviderRefund(providerRefund)">Подтвердить тестовый возврат ЮKassa</BaseButton><BaseButton variant="secondary" @click="confirmProviderRefund = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="confirmRefund" title="Тестовый возврат"><p v-if="target">Вернуть {{ rubles(target.amount_minor) }} в тестовом журнале и отменить оплаченные права по этому заказу? Реальные деньги не списываются.</p><BaseButton :disabled="busy || !target" @click="target && reconcile(target, true)">Подтвердить тестовый возврат</BaseButton><BaseButton variant="secondary" @click="confirmRefund = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
