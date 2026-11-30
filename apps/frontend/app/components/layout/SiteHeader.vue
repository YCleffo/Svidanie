<script setup lang="ts">
import { Heart, ArrowRight } from '@lucide/vue'
defineProps<{ minimal?: boolean }>()
const { branding, displayName } = useBranding()
</script>

<template>
  <header class="site-header" :class="{ 'site-header--minimal': minimal }">
    <div class="site-shell header-inner">
      <NuxtLink to="/" class="brand" aria-label="На главную">
        <img v-if="branding.logoUrl" :src="branding.logoUrl" alt="" class="brand-icon" width="38" height="38">
        <span v-else class="brand-icon brand-mark"><Heart :size="20" aria-hidden="true" /></span>
        <span class="brand-name">{{ displayName }}</span>
      </NuxtLink>
      <div v-if="!minimal" class="header-links"><NuxtLink to="/account" class="header-action">Кабинет</NuxtLink><NuxtLink to="/constructor" class="header-action">Создать <ArrowRight :size="16" aria-hidden="true" /></NuxtLink></div>
    </div>
  </header>
</template>

<style scoped>
.site-header--minimal{border:0;background:transparent}.site-header--minimal .header-inner{justify-content:center;min-height:100px}.site-header--minimal .brand-name{font-size:2rem}.site-header--minimal .brand-icon{width:48px;height:48px;flex-basis:48px}@media(max-width:480px){.site-header--minimal .header-inner{min-height:88px}.site-header--minimal .brand-name{font-size:1.8rem}.site-header--minimal .brand-icon{width:43px;height:43px;flex-basis:43px}}
</style>