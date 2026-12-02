<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { StarsConfig, AddonProduct } from '#shared/types/payments'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Telegram Stars' })
interface StarsTariff {
  product: 'publication' | AddonProduct
  label: string
  amount_xtr: number
  enabled: boolean
  revision: number
}
const titles: Record<StarsTariff['product'], string> = {
  publication: 'Публикация', edit: 'Дополнительная правка', extend30: 'Продление на 30 дней',
  extend90: 'Продление на 90 дней', extend365: 'Продление на 365 дней',
}
const rows = ref<StarsTariff[]>([])
const available = ref(false)
const busy = ref(false)
const error = ref('')
const success = ref('')
async function load() {
  busy.value = true; error.value = ''
  try { rows.value = await $fetch<StarsTariff[]>('/api/admin/payments/stars/tariffs'); available.value = (await $fetch<StarsConfig>('/api/payments/stars/config')).available }
  catch { error.value = 'Не удалось загрузить тарифы.' }
  finally { busy.value = false }
}
async function save(row: StarsTariff) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    const { product, label, amount_xtr, enabled, revision } = row
    const result = await $fetch<StarsTariff>('/api/admin/payments/stars/tariffs/' + product, { method: 'PUT', body: { label, amount_xtr, enabled, revision } })
    rows.value = rows.value.map(item => item.product === product ? result : item)
    success.value = 'Тариф сохранён.'
  } catch { error.value = 'Не удалось сохранить тариф. Проверьте цену и обновите данные.' }
  finally { busy.value = false }
}
onMounted(load)
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Telegram Stars</h1><p>Отдельные тарифы цифровых услуг в XTR.</p></div>
    <BaseNotice kind="info">{{ available ? "Приём Stars разрешён сервером. Доступны только включённые тарифы." : "Приём оплаты отключён. Настройка тарифов не активирует реальные платежи." }}</BaseNotice>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <BaseButton variant="secondary" :disabled="busy" @click="load">Обновить тарифы</BaseButton>
    <div class="stars-tariffs">
      <form v-for="row in rows" :key="row.product" class="editor-panel editor-content" @submit.prevent="save(row)">
        <h2>{{ titles[row.product] }}</h2>
        <label class="field">Название для счёта<input v-model="row.label" class="ui-input" required maxlength="100" :disabled="busy"></label>
        <label class="field">Цена, Stars (XTR)<input v-model.number="row.amount_xtr" class="ui-input" type="number" min="1" max="10000" step="1" required :disabled="busy"></label>
        <label class="scenario-option"><input v-model="row.enabled" type="checkbox" :disabled="busy"> Подготовить тариф к запуску</label>
        <BaseButton type="submit" :disabled="busy">Сохранить тариф</BaseButton>
      </form>
    </div>
  </main>
</template>
<style scoped>
.stars-tariffs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:12px;margin-top:14px}.stars-tariffs h2{font-weight:750}
</style>