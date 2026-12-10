<script setup lang="ts">
import CookieNotice from '~/components/layout/CookieNotice.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import BuildRecoveryNotice from '~/components/layout/BuildRecoveryNotice.vue'
import { neutralBranding, type PublicBranding } from '#shared/types/branding'
import { publicPage, siteOrigin, indexEnabled, structuredPage } from '#shared/utils/site-seo'
import { brandForeground, brandInk } from '#shared/utils/brand-color'

const route = useRoute()
await useAsyncData('public-branding', () => $fetch<PublicBranding>('/internal/branding'), { default: neutralBranding })
const { branding, displayName } = useBranding()
const motionPaused = useState('ambient-disabled', () => false)
onMounted(() => {
  try { motionPaused.value = localStorage.getItem('ambient-disabled') === '1' } catch { /* optional preference */ }
})

const config = useRuntimeConfig().public
const origin = computed(() => siteOrigin(config.siteOrigin))
const canonicalPath = computed(() => route.path.replace(/\/+$/, '') || '/')
const seo = computed(() => publicPage(canonicalPath.value))
const title = computed(() => seo.value?.title || branding.value.seoTitle || displayName.value)
const indexable = computed(() => !!seo.value && indexEnabled(config.indexPublic, origin.value))
const description = computed(() => seo.value?.description || branding.value.description)
const jsonLd = computed(() => structuredPage(canonicalPath.value, origin.value, indexable.value, displayName.value, title.value, description.value))
useHead(() => ({
  script: jsonLd.value ? [{ key: 'public-page-schema', type: 'application/ld+json', innerHTML: jsonLd.value }] : [],
  htmlAttrs: { style: { '--site-brand-accent': branding.value.primaryColor } },
  title: title.value,
  titleTemplate: value => !value || value === displayName.value || value === branding.value.seoTitle ? (value || displayName.value) : value + ' — ' + displayName.value,
  meta: [
    { name: 'description', content: seo.value ? description.value : displayName.value },
    { name: 'application-name', content: displayName.value },
    { name: 'apple-mobile-web-app-title', content: displayName.value },
    { name: 'robots', content: indexable.value ? 'index, follow' : 'noindex, nofollow, noarchive' },
    ...(seo.value ? [
      { property: 'og:site_name', content: displayName.value },
      { property: 'og:type', content: 'website' },
      { property: 'og:locale', content: 'ru_RU' },
      { property: 'og:title', content: title.value },
      { property: 'og:description', content: description.value },
      { name: 'twitter:card', content: 'summary_large_image' },
      { name: 'twitter:title', content: title.value },
      { name: 'twitter:description', content: description.value },
      ...(origin.value ? [
        { property: 'og:url', content: origin.value + canonicalPath.value },
        { property: 'og:image', content: origin.value + '/og/' + seo.value.image + '.png' },
        { property: 'og:image:width', content: '1200' },
        { property: 'og:image:height', content: '630' },
        { property: 'og:image:alt', content: title.value },
        { name: 'twitter:image', content: origin.value + '/og/' + seo.value.image + '.png' },
      ] : []),
    ] : []),
  ],
  link: [
    ...(branding.value.faviconUrl ? [{ rel: 'icon' as const, href: branding.value.faviconUrl }] : []),
    ...(seo.value && origin.value ? [{ rel: 'canonical' as const, href: origin.value + canonicalPath.value }] : []),
  ],
}))

</script>

<template>
  <div :style="{ '--brand-primary': branding.primaryColor, '--brand-foreground': brandForeground(branding.primaryColor), '--brand-ink': brandInk(branding.primaryColor) }" class="min-h-dvh">
    <NuxtLayout><NuxtPage /></NuxtLayout>
    <LegalFooter v-if="route.path !== '/setup' && !route.path.startsWith('/admin') && !route.meta.themedFooter" />
    <CookieNotice v-if="route.path !== '/setup' && route.path !== '/admin/setup' && route.path !== '/admin/login'" />
    <BuildRecoveryNotice />
  </div>
</template>
