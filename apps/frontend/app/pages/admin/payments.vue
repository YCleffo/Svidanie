<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage } from '#shared/types/admin'
import { paymentLabels, rubles, type AdminOrder, type PaymentConfig, type Tariff } from '#shared/types/payments'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Платежи' })
const config = ref<PaymentConfig | null>(null)
const tariff = ref<Tariff | null>(null)
const rows = ref<AdminOrder[]>([])
const total = ref(0)
const offset = ref(0)
const filter = ref('')
const modeFilter = ref('')
const busy = ref(false)
const error = ref('')
const success = ref('')
async function load() {
  config.value = await $fetch('/api/payments/config')
  tariff.value = { ...config.value!.tariff }
  await loadOrders()
}
async function loadOrders() {
  try { const result = await $fetch<AdminPage<AdminOrder>>('/api/admin/payments', { query: { limit: 30, offset: offset.value, status: filter.value || undefined, payment_mode: modeFilter.value || undefined } }); rows.value = result.items; total.value = result.total } catch { error.value = 'Не удалось загрузить заказы.' }
}
onMounted(async () => { try { await load() } catch { error.value = 'Не удалось загрузить платежи.' } })
async function save() {
  if (!tariff.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/payments/tariff', { method: 'PUT', body: tariff.value }); await load(); success.value = 'Тариф сохранён.' }
  catch { error.value = 'Не удалось сохранить тариф. Проверьте сумму и версию.' }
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
    <div class="section-heading"><h1>Платежи</h1><p>Тариф и журнал заказов. Секретные ключи не хранятся в интерфейсе.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section v-if="config && tariff" class="editor-panel editor-content">
      <h2>Тариф публикации</h2><p>Режим: {{ config.mode }} · {{ config.available ? 'Приём доступен' : 'Приём выключен' }}</p>
      <form class="editor-content" @submit.prevent="save">
        <label class="field">Название тарифа<input v-model="tariff.label" class="ui-input" required maxlength="100"></label>
        <label class="field">Цена в копейках<input v-model.number="tariff.amount_minor" type="number" min="100" max="70000000" step="1" required class="ui-input"></label>
        <p>{{ rubles(tariff.amount_minor) }}</p>
        <label class="scenario-option"><input v-model="tariff.enabled" type="checkbox"> Разрешить новые заказы</label>
        <BaseButton type="submit" :disabled="busy">Сохранить тариф</BaseButton>
      </form>
    </section>
    <section class="editor-panel editor-content"><h2>Заказы</h2><div class="analytics-toolbar"><label>Статус<select v-model="filter" class="ui-input" @change="offset = 0; loadOrders()"><option value="">Все</option><option v-for="(label, value) in paymentLabels" :key="value" :value="value">{{ label }}</option></select></label><label>Режим<select v-model="modeFilter" class="ui-input" @change="offset = 0; loadOrders()"><option value="">Все</option><option value="yookassa_live">Реальные</option><option value="yookassa_test">ЮKassa тест</option><option value="mock">Имитация</option></select></label></div><p>Всего: {{ total }}</p><p v-if="!rows.length">Заказов пока нет.</p>
      <article v-for="row in rows" :key="row.id" class="admin-record"><div><strong>{{ rubles(row.amount_minor) }} · {{ paymentLabels[row.status] }}</strong><small>{{ row.mode }} · {{ row.id }}</small><small v-if="row.provider_id">ЮKassa ID: {{ row.provider_id }}</small></div><BaseButton v-if="['creating','pending'].includes(row.status)" variant="secondary" :disabled="busy" @click="refresh(row.id)">Проверить статус</BaseButton></article>
      <div class="analytics-toolbar"><BaseButton variant="secondary" :disabled="offset === 0 || busy" @click="offset -= 30; loadOrders()">Назад</BaseButton><BaseButton variant="secondary" :disabled="offset + 30 >= total || busy" @click="offset += 30; loadOrders()">Далее</BaseButton></div>
    </section>
  </main>
</template>
