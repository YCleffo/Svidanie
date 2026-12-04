<script setup lang="ts">
import SiteHeader from '~/components/layout/SiteHeader.vue'
const { displayName } = useBranding()
const route = useRoute()
const refCode = computed(() => typeof route.query.ref === 'string' && /^[a-f0-9]{24}$/.test(route.query.ref) ? route.query.ref : '')
useHead({ title: 'Партнёрская программа' })
</script>
<template>
  <div>
    <SiteHeader minimal />
    <main class="site-shell partner-landing">
      <div class="partner-art" aria-hidden="true">♡</div>
      <h1>Делись теплом.<br>Стань партнёром {{ displayName }}.</h1>
      <p>Рассказывай о сервисе, делись собственной ссылкой и отслеживай подтверждённые покупки привлечённых клиентов.</p>
      <NuxtLink :to="{ path: '/account', query: refCode ? { ref: refCode } : {} }" class="ui-button ui-button--primary">{{ refCode ? 'Принять приглашение партнёра' : 'Подать заявку в кабинете' }}</NuxtLink>
      <section class="partner-steps"><h2>Как это работает</h2><p>1. Подай заявку после входа через Telegram.</p><p>2. После одобрения получишь персональную ссылку.</p><p>3. Статистика учитывает подтверждённые реальные покупки, за вычетом полностью возвращённых заказов.</p><p>Условия вознаграждения и выплаты ещё не утверждены. Сейчас доступна регистрация интереса и статистика, без обещания выплат.</p></section>
      <NuxtLink to="/" class="back-link">← На главную</NuxtLink>
    </main>
  </div>
</template>
<style scoped>
.partner-landing{max-width:720px;text-align:center;padding:44px 0;display:grid;justify-items:center;gap:22px}.partner-art{display:grid;place-items:center;width:100px;height:100px;border-radius:32px;background:#fae8ee;color:#b33268;font-size:4.6rem;line-height:1}.partner-landing h1{font-size:clamp(2rem,5vw,3.4rem);line-height:1.12;font-weight:800;letter-spacing:-.04em}.partner-landing>p{max-width:50ch;line-height:1.7;color:var(--muted)}.partner-steps{padding:24px;border-radius:24px;background:#fff;text-align:left;display:grid;gap:12px;line-height:1.6}.partner-steps h2{font-weight:750;font-size:1.35rem}
</style>
