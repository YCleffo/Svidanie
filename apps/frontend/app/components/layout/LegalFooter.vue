<script setup lang="ts">
import { Heart } from '@lucide/vue'
defineProps<{ audience?: 'her' | 'him', compact?: boolean }>()
const { branding, displayName } = useBranding()
const opened = useState('cookie-settings-open', () => false)
</script>
<template>
  <footer class="legal-footer site-shell" :class="{ 'legal-footer--compact': compact }">
    <NuxtLink v-if="!compact" to="/" class="footer-brand" :aria-label="displayName + ' — на главную'"><img v-if="branding.logoUrl" :src="branding.logoUrl" alt="" width="88" height="88"><Heart v-else :size="36" aria-hidden="true" /></NuxtLink>
    <nav aria-label="Правовая информация" class="flex flex-wrap justify-center gap-x-5 gap-y-3">
      <NuxtLink to="/offer">Публичная оферта</NuxtLink><NuxtLink to="/privacy">Конфиденциальность</NuxtLink><NuxtLink to="/cookies">Политика cookies</NuxtLink><NuxtLink to="/consent">Обработка данных</NuxtLink><button type="button" @click="opened = true">Настройки cookies</button>
      <template v-if="!compact"><NuxtLink to="/date">Свидания</NuxtLink><NuxtLink to="/birthday">День рождения</NuxtLink><NuxtLink v-if="audience !== 'him'" to="/march-8">8 Марта</NuxtLink><NuxtLink v-if="audience !== 'her'" to="/february-23">23 Февраля</NuxtLink><NuxtLink to="/new-year">Новый год</NuxtLink><NuxtLink to="/valentine">День святого Валентина</NuxtLink><NuxtLink to="/partners">Партнёрская программа</NuxtLink><NuxtLink to="/account">Личный кабинет</NuxtLink></template>
      <NuxtLink v-if="!compact" to="/purchase">Тарифы и условия покупки</NuxtLink><NuxtLink to="/support">Поддержка</NuxtLink>
      <a v-if="branding.supportTelegram" :href="'https://t.me/' + branding.supportTelegram" target="_blank" rel="noopener noreferrer">Поддержка в Telegram</a>
      <a v-if="branding.contactEmail" :href="'mailto:' + branding.contactEmail">{{ branding.contactEmail }}</a>
    </nav>
  </footer>
</template>
<style scoped>
.legal-footer{display:grid;justify-items:center;text-align:center;gap:16px;padding-block:42px 100px;color:var(--occasion-ink,#786570);font-size:.8rem;transition:color .3s ease}.footer-brand{display:grid;place-items:center;width:88px;height:88px;color:var(--occasion-accent,#840645)}.footer-brand img{width:88px;height:88px;object-fit:contain}.legal-footer nav{width:100%;min-width:0;row-gap:0}.legal-footer nav :is(a,button){display:inline-flex;align-items:center;justify-content:center;min-height:44px;max-width:100%;overflow-wrap:anywhere;white-space:normal}.legal-footer a:hover,.legal-footer button:hover{color:var(--occasion-hover,#a8295e);text-decoration:underline}
@media(prefers-reduced-motion:reduce){.legal-footer{transition:none}}
.legal-footer--compact{padding-block:4px 20px}
</style>
