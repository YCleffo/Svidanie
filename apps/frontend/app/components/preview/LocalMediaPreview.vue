<script setup lang="ts">
import type { LocalMedia } from '#shared/utils/media-preview'
defineProps<{ media: LocalMedia }>()
</script>

<template>
  <div class="local-media-preview" :data-magnetic="media.kind === 'image' ? '' : undefined">
    <img v-if="media.kind === 'image'" :src="media.url" alt="Выбранное изображение">
    <audio v-else-if="media.kind === 'audio'" :src="media.url" controls preload="metadata" aria-label="Предпросмотр аудио" />
    <video v-else :src="media.url" controls playsinline preload="metadata" aria-label="Предпросмотр видео" />
  </div>
</template>
