<script setup lang="ts">
import SiteHeader from '~/components/layout/SiteHeader.vue'
import SupportDesk from '~/components/support/SupportDesk.vue'
useHead({ title: 'Поддержка', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
const { branding } = useBranding()
</script>
<template>
  <div>
    <SiteHeader />
    <main class="site-shell support-page">
      <div class="section-heading"><h1>Поддержка</h1><p>Обращения, ответы и вложения в одном месте.</p></div>
      <SupportDesk />
      <p v-if="branding.supportTelegram" class="support-contact">Также можно <a :href="'https://t.me/' + branding.supportTelegram" target="_blank" rel="noopener noreferrer">связаться с нами в Telegram</a>.</p>
    </main>
  </div>
</template>
<style scoped>
.support-page{display:grid;gap:18px;padding-block:28px 60px;max-width:1100px}.support-contact{font-size:.82rem;color:var(--muted,#756570)}.support-contact a{text-decoration:underline}
</style>
