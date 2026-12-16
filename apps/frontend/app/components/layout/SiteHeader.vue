<script setup lang="ts">
import { Heart, ArrowRight } from '@lucide/vue'
defineProps<{ minimal?: boolean }>()
const { branding, displayName } = useBranding()
</script>

<template>
  <header class="site-header" :class="{ 'site-header--minimal': minimal }">
    <div class="site-shell header-inner">
      <NuxtLink to="/" class="brand" aria-label="На главную">
        <img v-if="branding.logoUrl" :src="branding.logoUrl" :alt="displayName" class="brand-icon" width="108" height="108">
        <span v-else class="brand-icon brand-mark"><Heart :size="20" aria-hidden="true" /></span>
      </NuxtLink>
      <div v-if="!minimal" class="header-links"><NuxtLink to="/account" class="header-action">Мои открытки</NuxtLink><NuxtLink to="/constructor" class="header-action">Создать <ArrowRight :size="16" aria-hidden="true" /></NuxtLink></div>
    </div>
  </header>
</template>

<style scoped>
.site-header .header-inner{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);min-height:96px;gap:12px}
.site-header .brand{grid-column:2;justify-self:center;justify-content:center}
.site-header .brand-icon{width:84px;height:84px;flex:0 0 84px;object-fit:contain}
.site-header .header-links{grid-column:3;justify-self:end}
.site-header--minimal{border:0;background:transparent}
.site-header--minimal .header-inner{display:flex;justify-content:center;min-height:116px}
.site-header--minimal .brand-icon{width:112px;height:112px;flex-basis:112px}
@media(max-width:600px){
  .site-header:not(.site-header--minimal) .header-inner{grid-template-columns:1fr;gap:0;padding-block:4px}
  .site-header:not(.site-header--minimal) .brand,.site-header .header-links{grid-column:1;justify-self:center}
  .site-header .brand-icon{width:76px;height:76px;flex-basis:76px}
  .site-header--minimal .header-inner{min-height:100px}
  .site-header--minimal .brand-icon{width:96px;height:96px;flex-basis:96px}
}
</style>
