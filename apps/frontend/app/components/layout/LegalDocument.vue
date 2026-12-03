<script setup lang="ts">
import SiteHeader from './SiteHeader.vue'
import type { PaymentConfig } from '#shared/types/payments'
import { rubles } from '#shared/types/payments'
import type { LegalRevision, LegalSlug } from '#shared/types/legal'

const props = defineProps<{ kind: LegalSlug }>()
const { branding, displayName } = useBranding()
const { data: document, error, pending, refresh } = await useFetch<LegalRevision>(() => '/internal/legal/' + props.kind)
const { data: payment } = await useFetch<PaymentConfig>('/api/payments/config', { server: false })
useHead(() => ({ title: document.value?.title ?? 'Юридический документ' }))
const opened = useState('cookie-settings-open', () => false)
function escapeText(value: string) {
  return value.replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]!)
}
const body = computed(() => (document.value?.body ?? '').replace(/\[\[(brand|tariff|addons)\]\]/g, (_, token: string) => {
  if (token === 'brand') return escapeText(displayName.value)
  if (!payment.value) return ''
  if (token === 'tariff') return escapeText('Текущий тариф: ' + rubles(payment.value.tariff.amount_minor) + '.')
  return escapeText(payment.value.addons.filter(addon => addon.enabled).map(addon => addon.label + ' — ' + rubles(addon.amount_minor)).join('; '))
}))
</script>
<template>
  <div class="legal-page">
    <SiteHeader minimal />
    <main class="site-shell legal-document">
      <NuxtLink to="/" class="legal-back">← На главную</NuxtLink>
      <p v-if="pending" role="status">Загрузка документа…</p>
      <div v-else-if="error || !document" role="alert">
        <h1>Документ недоступен</h1>
        <p>Не удалось получить опубликованную редакцию.</p>
        <button class="ui-button ui-button--secondary" type="button" @click="refresh()">Повторить</button>
      </div>
      <template v-else>
        <h1>{{ document.title }}</h1>
        <p class="legal-meta">{{ displayName }} · <a href="https://lovrenta.ru">lovrenta.ru</a></p>
        <p class="legal-meta">Дата редакции: {{ document.effective_on.split('-').reverse().join('.') }}</p>
        <div v-if="document.notice" class="legal-warning">{{ document.notice }}</div>
        <!-- The backend permits only a restricted set of HTML elements and link protocols. -->
        <!-- eslint-disable-next-line vue/no-v-html -->
        <div class="legal-body" v-html="body" />
        <button v-if="kind === 'cookies'" class="ui-button ui-button--primary" type="button" @click="opened = true">Изменить настройки cookies</button>
        <p v-if="branding.supportTelegram" class="legal-contact"><a :href="'https://t.me/' + branding.supportTelegram" target="_blank" rel="noopener noreferrer">Поддержка в Telegram</a></p>
        <p v-if="branding.contactEmail" class="legal-contact">Контакт сервиса: <a :href="'mailto:' + branding.contactEmail">{{ branding.contactEmail }}</a></p>
      </template>
    </main>
  </div>
</template>
<style scoped>
.legal-page{background:#fcfafb;min-height:100vh}.legal-document{max-width:760px;padding:30px 0 45px;line-height:1.75;color:#53444e}.legal-back{font-size:.85rem;color:#a8295e}.legal-document h1{font-size:clamp(2rem,5vw,3rem);line-height:1.15;font-weight:800;letter-spacing:-.045em;margin:24px 0 10px;color:#30252a}.legal-document p,.legal-body :deep(p){margin:8px 0}.legal-meta{font-size:.78rem;color:#776673}.legal-warning{padding:15px 18px;background:#f8eee1;border-radius:15px;font-size:.9rem;margin:20px 0}.legal-contact a,.legal-body :deep(a){color:#a8295e;text-decoration:underline}
.legal-body{overflow-wrap:anywhere;overflow-x:auto}.legal-body :deep(h2),.legal-body :deep(h3),.legal-body :deep(h4){font-weight:750;margin:24px 0 8px;color:#30252a}.legal-body :deep(h2){font-size:1.18rem}.legal-body :deep(ul){list-style:disc;padding-inline-start:1.5rem}.legal-body :deep(ol){list-style:decimal;padding-inline-start:1.5rem}.legal-body :deep(table){border-collapse:collapse;width:100%;margin:12px 0}.legal-body :deep(td),.legal-body :deep(th){border:1px solid var(--line,#e3d8de);padding:8px;text-align:left}.legal-body :deep(blockquote){border-inline-start:3px solid var(--line,#e3d8de);padding-inline-start:12px}
</style>
