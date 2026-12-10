<script setup lang="ts">
import LocalMediaPreview from './LocalMediaPreview.vue'
import { extraPagePhoto, visibleExtraPages, type ExtraPage } from '#shared/utils/recipient-flow'
import type { LocalMedia } from '#shared/utils/media-preview'
const props = defineProps<{ pages?: ExtraPage[], items?: LocalMedia[] }>()
const visible = computed(() => visibleExtraPages(props.pages).map(page => ({ ...page, photo: extraPagePhoto(page, props.items ?? []) })))
</script>
<template>
  <div v-if="visible.length" class="extra-pages-summary">
    <section v-for="(page,index) in visible" :key="index" class="extra-page-summary">
      <p class="eyebrow">Страница {{ index + 2 }}</p>
      <h3>{{ page.title || 'Для тебя' }}</h3>
      <p v-if="page.message" class="extra-page-message">{{ page.message }}</p>
      <LocalMediaPreview v-if="page.photo" :media="page.photo" data-page-photo />
    </section>
  </div>
</template>
<style scoped>
.extra-pages-summary{display:grid;gap:12px;min-width:0}
.extra-page-summary{padding:16px 0;border-top:1px solid var(--line);min-width:0}
.extra-page-summary h3{margin:8px 0;font-size:1.05rem}
.extra-page-message{white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
</style>
