<script setup lang="ts">
import { RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'

withDefaults(defineProps<{ title: string, description?: string, refresh?: () => unknown, refreshing?: boolean, refreshDisabled?: boolean, refreshLabel?: string }>(), {
  description: '', refresh: undefined, refreshing: false, refreshDisabled: false, refreshLabel: 'Обновить',
})
</script>

<template>
  <header class="admin-page-header">
    <div class="admin-page-heading">
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
    <div v-if="refresh || $slots.actions" class="admin-page-header-actions">
      <BaseButton v-if="refresh" icon-only variant="secondary" :loading="refreshing" :disabled="refreshDisabled" :aria-label="refreshLabel" :title="refreshLabel" @click="refresh()"><RefreshCw :size="19" aria-hidden="true" /></BaseButton>
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped>
.admin-page-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; min-width: 0; }
.admin-page-heading { display: grid; gap: 9px; flex: 1 1 0; min-width: 0; overflow-wrap: anywhere; }
.admin-page-heading h1 { font-size: clamp(1.55rem, 3vw, 2.15rem); line-height: 1.15; letter-spacing: -.035em; font-weight: 740; margin: 0; }
.admin-page-heading p { color: var(--muted); font-size: .875rem; line-height: 1.6; margin: 0; }
.admin-page-header-actions { display: flex; align-items: center; flex: 0 0 auto; gap: 8px; }
</style>
