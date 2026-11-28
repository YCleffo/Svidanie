<script setup lang="ts">
import DecorativeBackground from './DecorativeBackground.vue'
import { Heart, Sparkles, Gift, Flower2 } from '@lucide/vue'
import { previewTitle, type PreviewDraft } from '#shared/utils/invitation-preview'

const props = defineProps<{ draft: PreviewDraft, live?: boolean }>()
const symbol = computed(() => ({ heart: Heart, gift: Gift, flower: Flower2 })[props.draft.icon])
</script>

<template>
  <div :key="draft.templateId + ':' + draft.theme + ':' + draft.animation" class="invitation-card" :data-theme="draft.theme" :data-animation="draft.animation" :data-motif="draft.icon">
    <DecorativeBackground :config="draft.background" />
    <div class="card-ornaments" aria-hidden="true"><span v-for="index in 6" :key="index" /></div>
    <div class="card-decoration" aria-hidden="true"><Sparkles :size="24" /></div>
    <div class="envelope" aria-hidden="true">
      <div class="envelope-paper"><component :is="symbol" :size="42" :stroke-width="1.5" /></div>
      <div class="envelope-front" />
    </div>
    <p class="preview-kicker">Личное послание</p>
    <h2>{{ previewTitle(draft) }}</h2>
    <p class="preview-message">{{ draft.message.trim() || draft.defaultMessage }}</p>
    <span v-if="!live" class="preview-pill">Предпросмотр</span>
  </div>
</template>
