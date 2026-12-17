<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import MerchantCredentials from '~/components/admin/MerchantCredentials.vue'
import PromotionsPanel from '~/components/admin/PromotionsPanel.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import PriceAmount from '~/components/ui/PriceAmount.vue'
import { paymentModeLabels, type PaymentConfig, type StarsConfig, type StarsTariff, type Tariff, type AddonTariff } from '#shared/types/payments'

function oldPrice(value: number | string | null | undefined): number | null {
  if (value === '' || value === null || value === undefined) return null
  const amount = Number(value)
  return Number.isInteger(amount) && amount > 0 ? amount : null
}
function oldPriceValid(amount: number, old: number | string | null | undefined): boolean {
  const value = oldPrice(old)
  return value === null || value > amount
}
function savedOldPrice(amount: number, old: number | string | null | undefined, max = 70000000): number | null {
  const value = oldPrice(old)
  if (value !== null) return value
  const fallback = Math.min(max, amount * 2)
  return fallback > amount ? fallback : null
}

definePageMeta({ layout: 'admin' })
useHead({ title: 'Платежи' })
const config = ref<PaymentConfig | null>(null)
const tariff = ref<Tariff | null>(null)
const premium = ref<Tariff | null>(null)
const premiumBaseline = ref('')
const premiumStars = ref<StarsTariff | null>(null)
const premiumStarsBaseline = ref('')
const premiumStarsDirty = computed(() => !!premiumStars.value && JSON.stringify(premiumStars.value) !== premiumStarsBaseline.value)
const premiumDirty = computed(() => !!premium.value && JSON.stringify(premium.value) !== premiumBaseline.value)
const addons = ref<AddonTariff[]>([])
const tariffBaseline = ref('')
const addonBaseline = ref<Record<string, string>>({})
const tariffDirty = computed(() => !!tariff.value && JSON.stringify(tariff.value) !== tariffBaseline.value)
const addonDirty = (row: AddonTariff) => JSON.stringify(row) !== addonBaseline.value[row.product]
useUnsavedChanges(() => tariffDirty.value || premiumDirty.value || premiumStarsDirty.value || addons.value.some(addonDirty))
const busy = ref(false)
const loading = ref(false)
const merchant = useTemplateRef<InstanceType<typeof MerchantCredentials>>('merchant')
const promotions = useTemplateRef<InstanceType<typeof PromotionsPanel>>('promotions')
const refreshing = computed(() => loading.value || !!merchant.value?.busy || !!promotions.value?.busy)
async function refreshPage() { if (!refreshing.value && !busy.value) await Promise.all([reloadAll(), merchant.value?.refresh(), promotions.value?.refresh()]) }
const loadError = ref('')
const error = ref('')
const success = ref('')
const orderSwitchDescription = 'Выключите и сохраните тариф, чтобы остановить новые заказы. Уже созданные заказы сохранятся.'
const stars = ref<StarsConfig | null>(null)
async function load(savedProduct?: string) {
  config.value = await $fetch('/api/payments/config')
  stars.value = await $fetch<StarsConfig>('/api/payments/stars/config')
  if (!premiumStarsDirty.value || savedProduct === 'premium-stars') {
    const row = stars.value.tariffs.find(item => item.product === 'premium')
    premiumStars.value = row ? { ...row } : null
    premiumStarsBaseline.value = JSON.stringify(premiumStars.value)
  }
  if (!tariffDirty.value || savedProduct === 'publication') {
    tariff.value = { ...config.value!.tariff }
    tariffBaseline.value = JSON.stringify(tariff.value)
  }
  if (!premiumDirty.value || savedProduct === 'premium') {
    premium.value = config.value?.premium ? { ...config.value.premium } : null
    premiumBaseline.value = JSON.stringify(premium.value)
  }
  const current = new Map(addons.value.map(row => [row.product, row]))
  addons.value = config.value!.addons.map(row => {
    const existing = current.get(row.product)
    if (existing && row.product !== savedProduct && addonDirty(existing)) return existing
    addonBaseline.value[row.product] = JSON.stringify(row)
    return { ...row }
  })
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
  try { await $fetch('/api/admin/payments/tariff', { method: 'PUT', body: { ...tariff.value, old_amount_minor: savedOldPrice(tariff.value.amount_minor, tariff.value.old_amount_minor) } }); await load('publication'); success.value = 'Тариф сохранён.' }
  catch { error.value = 'Не удалось сохранить тариф. Проверьте цену, зачёркнутую цену и версию.' }
  finally { busy.value = false }
}
async function savePremiumStars() {
  const row = premiumStars.value
  if (!row || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { const { label, amount_xtr, enabled, revision } = row; await $fetch('/api/admin/payments/stars/tariffs/premium', { method: 'PUT', body: { label, amount_xtr, old_amount_xtr: savedOldPrice(amount_xtr, row.old_amount_xtr, 10000), enabled, revision } }); await load('premium-stars'); success.value = 'Тариф Premium Stars сохранён.' }
  catch { error.value = 'Не удалось сохранить Premium Stars. Проверьте цену, зачёркнутую цену и ревизию.' }
  finally { busy.value = false }
}
async function savePremium() {
  if (!premium.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/payments/premium', { method: 'PUT', body: { ...premium.value, old_amount_minor: savedOldPrice(premium.value.amount_minor, premium.value.old_amount_minor) } }); await load('premium'); success.value = 'Тариф Premium сохранён.' }
  catch { error.value = 'Не удалось сохранить Premium. Проверьте цену, зачёркнутую цену и ревизию.' }
  finally { busy.value = false }
}
async function saveAddon(row: AddonTariff) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const { label, amount_minor, enabled, revision } = row
    await $fetch('/api/admin/payments/addons/' + row.product, { method: 'PUT', body: { label, amount_minor, old_amount_minor: savedOldPrice(amount_minor, row.old_amount_minor), enabled, revision } })
    await load(row.product); success.value = 'Дополнительный тариф сохранён.'
  } catch { error.value = 'Не удалось сохранить тариф. Проверьте цену, зачёркнутую цену и версию.' }
  finally { busy.value = false }
}
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Платежи" :refresh="refreshPage" :refreshing="refreshing" :refresh-disabled="busy" refresh-label="Обновить" />
    <BaseNotice v-if="loadError" kind="error">{{ loadError }}</BaseNotice>
    <BaseButton v-if="loadError" variant="secondary" :disabled="loading || busy" @click="reloadAll">Повторить загрузку</BaseButton>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <MerchantCredentials ref="merchant" @saved="reloadAll" />
    <PromotionsPanel ref="promotions" />
    <p v-if="loading && !config" role="status">Загрузка платежей…</p>
    <section v-if="config && tariff" class="editor-panel editor-content">
      <h2>Тариф публикации</h2><p>Режим: {{ paymentModeLabels[config.mode] }} · {{ config.available ? 'Приём доступен' : 'Приём выключен' }}</p>
      <BaseNotice v-if="config.mode === 'yookassa_test'" kind="info">Подключён тестовый магазин ЮKassa. Заказы не являются реальными продажами.</BaseNotice>
      <BaseNotice v-else-if="config.mode === 'disabled'" kind="info">Приём платежей выключен: завершите установку в «Настройке сервиса» или проверьте настройки магазина и окружения.</BaseNotice>
      <form class="editor-content" :inert="busy" @submit.prevent="save">
        <label class="field">Название тарифа<input v-model="tariff.label" class="ui-input" required maxlength="100" placeholder="Например, Публикация открытки"></label>
        <label class="field">Настоящая цена, копейки<input v-model.number="tariff.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input" placeholder="Например, 9900"></label>
        <label class="field">Фейковая цена (зачёркнутая), копейки<input v-model.number="tariff.old_amount_minor" type="number" :min="(tariff.amount_minor || 0) + 1" max="70000000" step="1" class="ui-input" placeholder="Например, 19900"></label>
        <p aria-live="polite"><PriceAmount :amount="tariff.amount_minor || 0" :old-amount="oldPrice(tariff.old_amount_minor)" mode="yookassa_live" /></p>
        <p v-if="!oldPriceValid(tariff.amount_minor || 0, tariff.old_amount_minor)" class="demo-note">Зачёркнутая цена должна быть больше настоящей.</p>
        <BaseSwitch v-model="tariff.enabled" label="Принимать новые заказы" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить тариф</BaseButton>
      </form>
    </section>
    <section class="editor-panel editor-content">
      <h2>Дополнительные тарифы</h2>
      <form v-if="premium" class="editor-content" :inert="busy" @submit.prevent="savePremium">
        <h3>Premium · 90 дней и 3 правки</h3>
        <label class="field">Название тарифа<input v-model="premium.label" class="ui-input" required maxlength="100"></label>
        <label class="field">Настоящая цена, копейки<input v-model.number="premium.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input"></label>
        <label class="field">Фейковая цена (зачёркнутая), копейки<input v-model.number="premium.old_amount_minor" type="number" :min="(premium.amount_minor || 0) + 1" max="70000000" step="1" class="ui-input"></label>
        <p aria-live="polite"><PriceAmount :amount="premium.amount_minor || 0" :old-amount="oldPrice(premium.old_amount_minor)" mode="yookassa_live" /></p>
        <p v-if="!oldPriceValid(premium.amount_minor || 0, premium.old_amount_minor)" class="demo-note">Зачёркнутая цена должна быть больше настоящей.</p>
        <BaseSwitch v-model="premium.enabled" label="Принимать новые заказы Premium" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy || !premiumDirty">Сохранить Premium</BaseButton>
      </form>
      <form v-if="premiumStars" class="editor-content" :inert="busy" @submit.prevent="savePremiumStars">
        <h3>Premium · Telegram Stars</h3>
        <label class="field">Название тарифа<input v-model="premiumStars.label" class="ui-input" required maxlength="100"></label>
        <label class="field">Настоящая цена, Stars<input v-model.number="premiumStars.amount_xtr" type="number" min="1" max="10000" step="1" required class="ui-input"></label>
        <label class="field">Фейковая цена (зачёркнутая), Stars<input v-model.number="premiumStars.old_amount_xtr" type="number" :min="(premiumStars.amount_xtr || 0) + 1" max="10000" step="1" class="ui-input"></label>
        <p aria-live="polite"><PriceAmount :amount="premiumStars.amount_xtr || 0" :old-amount="oldPrice(premiumStars.old_amount_xtr)" mode="telegram_stars" /></p>
        <p v-if="!oldPriceValid(premiumStars.amount_xtr || 0, premiumStars.old_amount_xtr)" class="demo-note">Зачёркнутая цена должна быть больше настоящей.</p>
        <BaseSwitch v-model="premiumStars.enabled" label="Принимать новые заказы Premium Stars" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy || !premiumStarsDirty">Сохранить Premium Stars</BaseButton>
      </form>
      <form v-for="row in addons" :key="row.product" class="editor-content" :inert="busy" @submit.prevent="saveAddon(row)">
        <p>{{ row.extension_days }} дней · {{ row.edit_credits }} правок</p>
        <label class="field">Название услуги<input v-model="row.label" class="ui-input" required maxlength="100" placeholder="Название услуги"></label>
        <label class="field">Настоящая цена, копейки<input v-model.number="row.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input" placeholder="Например, 4900"></label>
        <label class="field">Фейковая цена (зачёркнутая), копейки<input v-model.number="row.old_amount_minor" type="number" :min="(row.amount_minor || 0) + 1" max="70000000" step="1" class="ui-input" placeholder="Например, 9900"></label>
        <p aria-live="polite"><PriceAmount :amount="row.amount_minor || 0" :old-amount="oldPrice(row.old_amount_minor)" mode="yookassa_live" /></p>
        <p v-if="!oldPriceValid(row.amount_minor || 0, row.old_amount_minor)" class="demo-note">Зачёркнутая цена должна быть больше настоящей.</p>
        <BaseSwitch v-model="row.enabled" label="Принимать новые заказы" :description="orderSwitchDescription" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить дополнительный тариф</BaseButton>
      </form>
    </section>
  </main>
</template>
