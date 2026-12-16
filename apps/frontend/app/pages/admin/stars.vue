<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { Star } from '@lucide/vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import PriceAmount from '~/components/ui/PriceAmount.vue'
import type { StarsConfig, AddonProduct } from '#shared/types/payments'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Telegram Stars' })
interface StarsTariff {
  product: 'publication' | AddonProduct
  label: string
  amount_xtr: number
  old_amount_xtr?: number | null
  enabled: boolean
  revision: number
}
function oldPrice(value: number | string | null | undefined): number | null {
  if (value === '' || value === null || value === undefined) return null
  const amount = Number(value)
  return Number.isInteger(amount) && amount > 0 ? amount : null
}
function oldPriceValid(amount: number, old: number | string | null | undefined): boolean {
  const value = oldPrice(old)
  return value === null || value > amount
}
function savedOldPrice(amount: number, old: number | string | null | undefined): number | null {
  const value = oldPrice(old)
  if (value !== null) return value
  const fallback = Math.min(10000, amount * 2)
  return fallback > amount ? fallback : null
}
const titles: Record<StarsTariff['product'], string> = {
  publication: 'Публикация', edit: 'Дополнительная правка', extend30: 'Продление на 30 дней',
  extend90: 'Продление на 90 дней', extend365: 'Продление на 365 дней',
}
const rows = ref<StarsTariff[]>([])
const available = ref(false)
const baseline = ref<Record<string, string>>({})
const dirty = computed(() => rows.value.some(row => JSON.stringify(row) !== baseline.value[row.product]))
const canLeave = useUnsavedChanges(() => dirty.value)
const busy = ref(false)
const error = ref('')
const success = ref('')
async function load() {
  if (busy.value || !canLeave()) return
  busy.value = true; error.value = ''
  try { rows.value = await $fetch<StarsTariff[]>('/api/admin/payments/stars/tariffs'); baseline.value = Object.fromEntries(rows.value.map(row => [row.product, JSON.stringify(row)])); const config = await $fetch<StarsConfig>('/api/payments/stars/config'); available.value = config.available }
  catch { error.value = 'Не удалось загрузить тарифы.' }
  finally { busy.value = false }
}
async function save(row: StarsTariff) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const { product, label, amount_xtr, enabled, revision } = row
    const result = await $fetch<StarsTariff>('/api/admin/payments/stars/tariffs/' + product, { method: 'PUT', body: { label, amount_xtr, old_amount_xtr: savedOldPrice(amount_xtr, row.old_amount_xtr), enabled, revision } })
    rows.value = rows.value.map(item => item.product === product ? result : item)
    baseline.value[product] = JSON.stringify(result)
    success.value = 'Тариф сохранён.'
  } catch { error.value = 'Не удалось сохранить тариф. Проверьте цену и обновите данные.' }
  finally { busy.value = false }
}
onMounted(load)
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Telegram Stars" :refresh="load" :refreshing="busy" refresh-label="Обновить тарифы" />
    <BaseNotice kind="info">{{ available ? "Приём Stars разрешён сервером. Доступны только включённые тарифы." : "Приём оплаты отключён. Настройка тарифов не активирует реальные платежи." }}</BaseNotice>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <div class="stars-tariffs">
      <form v-for="row in rows" :key="row.product" class="editor-panel editor-content" :inert="busy" @submit.prevent="save(row)">
        <h2 class="stars-title"><Star :size="19" aria-hidden="true" />{{ titles[row.product] }}</h2>
        <label class="field">Название для счёта<input v-model="row.label" class="ui-input" required maxlength="100" :disabled="busy" placeholder="Название услуги"></label>
        <label class="field">Настоящая цена, Stars (XTR)<input v-model.number="row.amount_xtr" class="ui-input" type="number" min="1" max="10000" step="1" required :disabled="busy" placeholder="Например, 100"></label>
        <label class="field">Фейковая цена (зачёркнутая), Stars<input v-model.number="row.old_amount_xtr" class="ui-input" type="number" :min="(row.amount_xtr || 0) + 1" max="10000" step="1" :disabled="busy" placeholder="Например, 200"></label>
        <p aria-live="polite"><PriceAmount :amount="row.amount_xtr || 0" :old-amount="oldPrice(row.old_amount_xtr)" mode="telegram_stars" /></p>
        <p v-if="!oldPriceValid(row.amount_xtr || 0, row.old_amount_xtr)" class="demo-note">Зачёркнутая цена должна быть больше настоящей.</p>
        <BaseSwitch v-model="row.enabled" label="Тариф включён" :description="available ? 'Доступен для оплаты после сохранения.' : 'Станет доступен только после включения Stars на сервере.'" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить тариф</BaseButton>
      </form>
    </div>
  </main>
</template>
<style scoped>
.stars-tariffs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:12px}.stars-tariffs form{align-content:start;grid-template-rows:auto auto auto auto auto 1fr auto}.stars-title{display:flex;align-items:center;gap:8px;font-weight:750}.stars-title svg{flex:none;color:var(--brand-primary)}
</style>
