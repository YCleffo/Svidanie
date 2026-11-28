<script setup lang="ts">
import { neutralBranding, type PublicBranding } from '#shared/types/branding'
import { brandForeground, brandInk } from '#shared/utils/brand-color'

await useAsyncData('public-branding', () => $fetch<PublicBranding>('/internal/branding'), { default: neutralBranding })
const { branding, displayName } = useBranding()

useHead(() => ({
  title: branding.value.seoTitle || displayName.value,
  meta: [{ name: 'description', content: branding.value.description }],
  link: branding.value.faviconUrl ? [{ rel: 'icon', href: branding.value.faviconUrl }] : [],
}))
</script>

<template>
  <div :style="{ '--brand-primary': branding.primaryColor, '--brand-foreground': brandForeground(branding.primaryColor), '--brand-ink': brandInk(branding.primaryColor) }" class="min-h-dvh">
    <NuxtLayout><NuxtPage /></NuxtLayout>
  </div>
</template>
