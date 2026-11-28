<script setup lang="ts">
import { Image, Music, Video, Upload, Trash2 } from '@lucide/vue'
import type { LocalMedia, MediaKind } from '#shared/utils/media-preview'
import { mediaLimits } from '#shared/utils/media-preview'

const props = defineProps<{ media: LocalMedia | null, error: string, allowHeic?: boolean }>()
const emit = defineEmits<{ select: [file: File, kind: MediaKind], clear: [] }>()
const kind = ref<MediaKind>('image')
const input = useTemplateRef<HTMLInputElement>('input')
const choices = [
  { id: 'image', label: 'Фото', icon: Image },
  { id: 'audio', label: 'Аудио', icon: Music },
  { id: 'video', label: 'Видео', icon: Video },
] as const
const accept = computed(() => ({
  image: 'image/jpeg,image/png,image/webp,image/gif,image/avif' + (props.allowHeic ? ',.heic,.heif,image/heic,image/heif' : ''),
  audio: 'audio/mpeg,audio/wav,audio/x-wav,audio/ogg,audio/mp4,audio/webm',
  video: 'video/mp4,video/webm,video/quicktime',
})[kind.value])

function changed(event: Event) {
  const target = event.target
  if (!(target instanceof HTMLInputElement)) return
  const file = target.files?.[0]
  if (file) emit('select', file, kind.value)
  target.value = ''
}
</script>

<template>
  <div class="media-picker">
    <div class="media-tabs" role="group" aria-label="Тип медиа">
      <button v-for="choice in choices" :key="choice.id" type="button" class="media-tab" :aria-pressed="kind === choice.id" @click="kind = choice.id"><component :is="choice.icon" :size="18" aria-hidden="true" />{{ choice.label }}</button>
    </div>
    <input ref="input" type="file" :accept="accept" class="sr-only" aria-label="Медиафайл" tabindex="-1" @change="changed">
    <button type="button" class="media-drop" @click="input?.click()"><Upload :size="22" aria-hidden="true" /><strong>Выбрать файл</strong><small>До {{ mediaLimits[kind] / 1024 / 1024 }} МБ · только на устройстве</small></button>
    <p v-if="error" class="media-error" role="alert">{{ error }}</p>
    <div v-if="media" class="media-selected"><span>{{ media.name }}</span><button type="button" class="icon-button" aria-label="Удалить медиа" @click="emit('clear')"><Trash2 :size="18" aria-hidden="true" /></button></div>
  </div>
</template>
