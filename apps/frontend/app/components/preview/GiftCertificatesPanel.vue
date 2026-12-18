<script setup lang="ts">
import { Gift, RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseCopyField from '~/components/ui/BaseCopyField.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import PriceAmount from '~/components/ui/PriceAmount.vue'
import { paymentAmount, paymentLabels, type GiftCertificate, type PaymentConfig, type PaymentOrder } from '#shared/types/payments'
import { paymentContactProblem } from '#shared/utils/payment-contact'
import { hasPaymentVisit, markPaymentVisit } from '#shared/utils/payment-visit'
import PaymentContactField from '~/components/payment/PaymentContactField.vue'
const props = defineProps<{ config: PaymentConfig | null, disabled?: boolean, paymentBlocked?: boolean, telegram: boolean, orders: PaymentOrder[] }>()
const emit = defineEmits<{ changed: [], refresh: [order: PaymentOrder], stars: [order: PaymentOrder], simulate: [order: PaymentOrder, outcome: 'succeeded' | 'canceled'] }>()
const open = ref(false)
const rows = ref<GiftCertificate[]>([])
const total = ref(0)
const offset = ref(0)
const limit = ref(15)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const secret = ref('')
const issuedFor = ref('')
const issueTarget = ref<GiftCertificate | null>(null)
const buying = ref(false)
const loaded = ref(false)
const purchaseAvailable = ref(false)
const requestId = ref('')
const giftContact = ref('')
const giftContactError = ref('')
const request = { retry: 0, timeout: 15000 } as const
const labels = { awaiting_payment: 'Ожидает оплаты', available: 'Готов к передаче', redeemed: 'Использован', revoked: 'Отозван', cancelled: 'Заказ отменён', review: 'Требует проверки' }
const canBuy = computed(() => purchaseAvailable.value && loaded.value && !rows.value.some(row => row.status === 'awaiting_payment' || row.status === 'review') && props.config?.available && !props.paymentBlocked && !props.disabled && !props.orders.some(order => order.product === 'gift_certificate' && ['creating','pending','review'].includes(order.status)))
async function load(keepError = false) {
  if (busy.value) return
  busy.value = true; if (!keepError) error.value = ''
  try {
    const page = await $fetch<{ items: GiftCertificate[], total: number, purchase_available: boolean }>('/api/payments/gifts', { ...request, query: { limit: limit.value, offset: offset.value } })
    rows.value = page.items; total.value = page.total; purchaseAvailable.value = page.purchase_available; loaded.value = true
    if (issuedFor.value && rows.value.find(row => row.order_id === issuedFor.value)?.status !== 'available') { secret.value = ''; issuedFor.value = '' }
  } catch { purchaseAvailable.value = false; error.value = 'Не удалось получить сертификаты.' }
  finally { busy.value = false }
}
function page(value: { offset: number, limit: number }) { offset.value = value.offset; limit.value = value.limit; void load() }
function show() { open.value = true; buying.value = false; issueTarget.value = null; secret.value = ''; issuedFor.value = ''; notice.value = ''; offset.value = 0; void load() }
watch(open, value => { if (!value) { secret.value = ''; issuedFor.value = ''; issueTarget.value = null; buying.value = false } })
watch(() => props.orders.filter(row => row.product === 'gift_certificate').map(row => row.id + ':' + row.status + ':' + row.benefits_revoked).join('|'), () => { if (open.value && !busy.value) void load() })
async function buy() {
  if (!canBuy.value || busy.value || !props.config) return
  giftContactError.value = ''
  if (props.config.mode === 'yookassa_live') {
    const problem = paymentContactProblem(giftContact.value)
    giftContactError.value = problem
    if (problem) return
  }
  busy.value = true; error.value = ''; notice.value = ''
  requestId.value ||= crypto.randomUUID()
  try {
    await $fetch<PaymentOrder>('/api/payments/gifts/checkout', { ...request, method: 'POST', body: { order_id: requestId.value, tariff_revision: props.config.tariff.revision, currency: props.config.mode === 'telegram_stars' ? 'XTR' : 'RUB', customer_contact: giftContact.value.trim() || null } })
    requestId.value = ''; buying.value = false; offset.value = 0
    notice.value = 'Заказ создан. Подтверди оплату, чтобы получить код.'
  } catch { error.value = 'Создание заказа не подтверждено. Обнови список перед повторной попыткой.' }
  finally { busy.value = false }
  emit('changed'); await load(true)
}
async function issue() {
  const target = issueTarget.value
  if (!target || busy.value || props.disabled) return
  busy.value = true; error.value = ''; notice.value = ''; secret.value = ''; issuedFor.value = ''
  try {
    const value = await $fetch<{ code: string }>('/api/payments/gifts/' + target.order_id + '/code', { ...request, method: 'POST' })
    secret.value = value.code; issuedFor.value = target.order_id; issueTarget.value = null
    notice.value = 'Сохрани код и передай его получателю. Повторно этот код не показывается.'
  } catch { error.value = 'Не удалось выпустить код. Проверь статус сертификата.' }
  finally { busy.value = false }
  await load(true)
}
</script>
<template>
  <BaseButton variant="secondary" :disabled="disabled" block @click="show"><Gift :size="18" aria-hidden="true" />Подарочные сертификаты</BaseButton>
  <BaseDialog v-model="open" title="Подарочные сертификаты" :close-disabled="busy">
    <div class="editor-content">
      <p class="demo-note">1 сертификат = 1 публикация. Срок открытки — с активации.</p>
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseNotice v-if="notice" kind="info">{{ notice }}</BaseNotice>
      <template v-if="secret">
        <BaseCopyField label="Подарочный код" :value="secret" />
      </template>
      <template v-if="issueTarget">
        <p>{{ issueTarget.issued ? 'Старый код перестанет действовать. Выпустить новый?' : 'Выпустить одноразовый код сертификата?' }}</p>
        <BaseButton :loading="busy" :disabled="disabled" block @click="issue">Выпустить код</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" block @click="issueTarget = null">Отмена</BaseButton>
      </template>
      <template v-if="buying && config">
        <h3>Сертификат на публикацию</h3>
        <p>К оплате: <PriceAmount :amount="config.tariff.amount_minor" :old-amount="config.tariff.old_amount_minor" :mode="config.mode" strong /></p>
        <PaymentContactField v-if="config.mode === 'yookassa_live'" v-model="giftContact" :error="giftContactError" />
        <BaseButton :loading="busy" :disabled="!canBuy" block @click="buy">Создать заказ</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" block @click="buying = false">Отмена</BaseButton>
      </template>
      <BaseButton v-else-if="config" :disabled="!canBuy || busy" block @click="buying = true"><Gift :size="17" aria-hidden="true" /><span>Купить сертификат · <PriceAmount :amount="config.tariff.amount_minor" :old-amount="config.tariff.old_amount_minor" :mode="config.mode" /></span></BaseButton>
      <p v-if="!purchaseAvailable || !config?.available || paymentBlocked" class="demo-note">Покупка сейчас недоступна. Уже оплаченные сертификаты можно использовать.</p>
      <div class="gift-heading"><h3>Мои сертификаты</h3><BaseButton icon-only variant="secondary" :disabled="busy" title="Обновить сертификаты" aria-label="Обновить сертификаты" @click="load()"><RefreshCw :size="17" aria-hidden="true" /></BaseButton></div>
      <p v-if="loaded && !rows.length">Пока нет сертификатов.</p>
      <div v-for="row in rows" :key="row.order_id" class="editor-content gift-record">
        <strong>{{ labels[row.status] }}</strong>
        <small>{{ paymentAmount(row.order.amount_minor, row.order.mode) }} · {{ new Date(row.order.created_at).toLocaleDateString('ru-RU') }}</small>
        <small v-if="row.redeemed_at">Использован {{ new Date(row.redeemed_at).toLocaleDateString('ru-RU') }}</small>
        <BaseButton v-if="row.status === 'available'" variant="secondary" :disabled="busy || disabled" block @click="issueTarget = row">{{ row.issued ? 'Заменить код' : 'Получить код' }}</BaseButton>
        <template v-if="row.status === 'awaiting_payment'">
          <p>{{ paymentLabels[row.order.status] }}</p>
          <BaseButton v-if="row.order.status === 'pending' && row.order.confirmation_url && row.order.mode === 'telegram_stars' && telegram" :disabled="disabled" block @click="emit('stars', row.order)">Оплатить Stars</BaseButton>
          <a v-else-if="row.order.status === 'pending' && row.order.confirmation_url && row.order.mode !== 'telegram_stars' && !telegram" :href="row.order.confirmation_url" class="ui-button ui-button--primary" rel="noreferrer" @click="markPaymentVisit(row.order.id)">Перейти к оплате</a>
          <BaseButton v-if="['creating','pending'].includes(row.order.status) && (row.order.mode === 'telegram_stars' || hasPaymentVisit(row.order.id))" variant="secondary" :disabled="disabled || busy" block @click="emit('refresh', row.order)">Проверить оплату</BaseButton>
          <template v-if="config?.mode === 'mock' && row.order.mode === 'mock' && row.order.status === 'pending'">
            <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
            <BaseButton :disabled="disabled" block @click="emit('simulate', row.order, 'succeeded')">Подтвердить тестовую оплату</BaseButton>
            <BaseButton variant="secondary" :disabled="disabled" block @click="emit('simulate', row.order, 'canceled')">Отменить тестовую оплату</BaseButton>
          </template>
        </template>
      </div>
      <BasePagination :total="total" :offset="offset" :limit="limit" :disabled="busy" @change="page" />
    </div>
  </BaseDialog>
</template>
<style scoped>
.gift-heading{display:flex;align-items:center;justify-content:space-between;gap:8px}.gift-record{border-top:1px solid var(--line);padding-top:12px;min-width:0}.gift-record small{color:var(--muted)}
</style>
