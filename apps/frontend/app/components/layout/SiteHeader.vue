<script setup lang="ts">
import { Heart, ArrowRight } from '@lucide/vue'
const { branding, displayName } = useBranding()
</script>

<template>
  <header class="site-header">
    <div class="site-shell header-inner">
      <NuxtLink to="/" class="brand" aria-label="На главную">
        <img v-if="branding.logoUrl" :src="branding.logoUrl" alt="" class="brand-icon">
        <span v-else class="brand-icon brand-mark"><Heart :size="20" aria-hidden="true" /></span>
        <span class="brand-name">{{ displayName }}</span>
      </NuxtLink>
      <div class="header-links"><NuxtLink to="/account" class="header-action">Кабинет</NuxtLink><NuxtLink to="/constructor" class="header-action">Создать <ArrowRight :size="16" aria-hidden="true" /></NuxtLink></div>
    </div>
  </header>
</template>
