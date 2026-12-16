<script setup lang="ts">
import BaseNotice from '~/components/ui/BaseNotice.vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import { rubles, type PaymentConfig } from '#shared/types/payments'

useHead({ title: 'Тарифы и условия покупки', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
const { data: config, status, error, refresh } = await useFetch<PaymentConfig>('/internal/payment-config')
const addons = computed(() => config.value?.addons.filter(item => item.enabled) ?? [])
</script>

<template>
  <div>
    <SiteHeader minimal />
    <main class="site-shell purchase-page">
      <NuxtLink to="/" class="back-link">← На главную</NuxtLink>
      <h1>Тарифы и условия покупки</h1>
      <p>Создайте цифровое приглашение, проверьте его в предпросмотре и опубликуйте по ссылке. До оформления заказа можно посмотреть условия без входа.</p>
      <p v-if="status === 'idle' || status === 'pending'" role="status">Загружаем цены…</p>
      <BaseNotice v-else-if="error" kind="error">Не удалось загрузить цены. <button class="back-link" type="button" @click="refresh()">Повторить</button></BaseNotice>
      <template v-else-if="config">
        <BaseNotice v-if="config.mode === 'disabled'" kind="info">Приём платежей временно недоступен. Можно ознакомиться с тарифами и подготовить приглашение. Средства не списываются.</BaseNotice>
        <section class="editor-panel editor-content" aria-labelledby="publication-prices">
          <h2 id="publication-prices">Публикация</h2>
          <p v-if="config.tariff.enabled">{{ config.tariff.label }} — <s v-if="config.tariff.old_amount_minor && config.tariff.old_amount_minor > config.tariff.amount_minor" class="price-old">{{ rubles(config.tariff.old_amount_minor) }}</s> {{ rubles(config.tariff.amount_minor) }} за {{ config.validity_days }} дней.</p>
          <p v-if="config.premium?.enabled">{{ config.premium.label }} — <s v-if="config.premium.old_amount_minor && config.premium.old_amount_minor > config.premium.amount_minor" class="price-old">{{ rubles(config.premium.old_amount_minor) }}</s> {{ rubles(config.premium.amount_minor) }} за 90 дней, 3 правки включены.</p>
          <p v-if="!config.tariff.enabled && !config.premium?.enabled">Нет доступных тарифов публикации.</p>
          <template v-if="addons.length">
            <h2>Правки и продления</h2>
            <ul>
              <li v-for="addon in addons" :key="addon.product">{{ addon.label }} — <s v-if="addon.old_amount_minor && addon.old_amount_minor > addon.amount_minor" class="price-old">{{ rubles(addon.old_amount_minor) }}</s> {{ rubles(addon.amount_minor) }}. Правок: {{ addon.edit_credits }}<template v-if="addon.extension_days">, продление на {{ addon.extension_days }} дней</template>.</li>
            </ul>
          </template>
        </section>
      </template>
      <h2>Как оформить заказ</h2>
      <p>Для заказа нужен вход через Telegram. Сохраните приглашение в личном кабинете, выберите публикацию или дополнительную услугу и проверьте итоговую стоимость. Способ оплаты будет показан, только если он доступен.</p>
      <NuxtLink class="ui-button ui-button--primary" to="/constructor">Открыть конструктор</NuxtLink>
      <p class="purchase-links">
        <NuxtLink to="/offer">Публичная оферта</NuxtLink>
        <NuxtLink to="/offer#legal-refunds">Условия возврата</NuxtLink>
        <NuxtLink to="/offer#legal-contacts">Реквизиты исполнителя</NuxtLink>
        <NuxtLink to="/privacy">Конфиденциальность</NuxtLink>
        <NuxtLink to="/support">Поддержка</NuxtLink>
      </p>
    </main>
    <LegalFooter compact />
  </div>
</template>

<style scoped>
.purchase-page{max-width:760px;padding-block:30px;display:grid;gap:16px;justify-items:start;line-height:1.55;overflow-wrap:anywhere}
.purchase-page h1{font-size:clamp(1.7rem,5vw,2.6rem);font-weight:800;line-height:1.1}
.purchase-page h2{font-size:1.2rem;font-weight:750}
.purchase-page ul{list-style:disc;padding-inline-start:1.4rem}
.purchase-page section{width:100%;min-width:0}
.purchase-links{display:flex;flex-wrap:wrap;gap:8px 16px}
.purchase-links a{color:var(--brand-ink);text-decoration:underline}
.price-old{color:var(--muted);font-weight:500;margin-inline-end:4px}
</style>
