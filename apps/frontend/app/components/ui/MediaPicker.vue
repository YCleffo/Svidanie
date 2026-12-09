<script setup lang="ts">
import { Upload, Trash2 } from '@lucide/vue'
import BaseSegmented from './BaseSegmented.vue'
import type { LocalMedia, MediaKind } from '#shared/utils/media-preview'
import { mediaLimits } from '#shared/utils/media-preview'

const props = defineProps<{ media: LocalMedia | null, error: string, allowHeic?: boolean, disabled?: boolean, serverUpload?: boolean, progress?: number | null, processing?: boolean, filename?: string }>()
const emit = defineEmits<{ select: [file: File, kind: MediaKind], clear: [] }>()
const kind = ref<MediaKind>('image')
const input = useTemplateRef<HTMLInputElement>('input')
const dragging = ref(false)
const dropError = ref('')
const interactive = ref(false)
const blocked = computed(() => props.disabled || !interactive.value)
onMounted(() => { interactive.value = true })
const choices = [
  { value: 'image' as const, label: 'Фото' },
  { value: 'audio' as const, label: 'Аудио' },
  { value: 'video' as const, label: 'Видео' },
]
const accept = computed(() => ({
  image: 'image/jpeg,image/png,image/webp,image/gif,image/avif' + (props.allowHeic ? ',.heic,.heif,image/heic,image/heif' : ''),
  audio: 'audio/mpeg,audio/wav,audio/x-wav,audio/ogg,audio/mp4,audio/webm',
  video: 'video/mp4,video/webm,video/quicktime',
})[kind.value])
const transferring = computed(() => props.progress !== undefined && (props.progress !== null || props.processing))
watch(kind, () => { dropError.value = '' })
watch(blocked, () => { dragging.value = false })
function choose(files?: FileList | null) {
  if (blocked.value || !files?.length) return
  dropError.value = ''
  if (files.length !== 1) { dropError.value = 'Выберите один файл.'; return }
  emit('select', files[0]!, kind.value)
}
function changed(event: Event) {
  const target = event.target
  if (!(target instanceof HTMLInputElement)) return
  choose(target.files)
  target.value = ''
}
function dragOver(event: DragEvent) {
  if (!event.dataTransfer?.types.includes('Files')) return
  event.preventDefault()
  event.dataTransfer.dropEffect = blocked.value ? 'none' : 'copy'
  dragging.value = !blocked.value
}
function dragLeave(event: DragEvent) {
  if (event.relatedTarget instanceof Node && (event.currentTarget as HTMLElement).contains(event.relatedTarget)) return
  dragging.value = false
}
function drop(event: DragEvent) {
  event.preventDefault()
  dragging.value = false
  choose(event.dataTransfer?.files)
}
</script>

<template>
  <div class="media-picker">
    <BaseSegmented v-model="kind" :options="choices" label="Тип медиа" class="media-tabs" compact :disabled="blocked" />
    <input ref="input" type="file" :accept="accept" class="sr-only" aria-label="Медиафайл" tabindex="-1" :disabled="blocked" @change="changed">
    <button type="button" class="media-drop" :data-dragging="dragging" :disabled="blocked" aria-label="Выбрать файл" @click="input?.click()" @dragover="dragOver" @dragleave="dragLeave" @drop="drop">
      <Upload :size="22" aria-hidden="true" /><strong>Выбрать или перетащить файл</strong><small>До {{ mediaLimits[kind] / 1024 / 1024 }} МБ<template v-if="!serverUpload"> · только на устройстве</template></small>
    </button>
    <div v-if="transferring" class="media-upload-progress">
      <div class="media-upload-status"><span>{{ filename }}</span><strong role="status">{{ processing ? 'Обработка…' : progress === null ? 'Загрузка…' : 'Загрузка · ' + progress + '%' }}</strong></div>
      <progress v-if="!processing && progress !== null" :value="progress" max="100" aria-label="Загрузка файла" />
      <progress v-else aria-label="Обработка файла" />
    </div>
    <p v-if="dropError || error" class="media-error" role="alert">{{ dropError || error }}</p>
    <div v-if="media" class="media-selected"><span>{{ media.name }}</span><button type="button" class="icon-button" aria-label="Удалить медиа" :disabled="blocked" @click="emit('clear')"><Trash2 :size="18" aria-hidden="true" /></button></div>
  </div>
</template>
<style scoped>
.media-drop[data-dragging=true] { border-color: var(--brand-primary); background: color-mix(in srgb, var(--brand-primary) 8%, var(--surface)); }
.media-drop:disabled { cursor: not-allowed; opacity: .6; }
.media-upload-progress { display: grid; gap: 8px; min-width: 0; padding: 12px; background: var(--page); border: 1px solid var(--line); border-radius: var(--ui-control-radius); }
.media-upload-status { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; font-size: .85rem; overflow-wrap: anywhere; }
.media-upload-status strong { color: var(--brand-primary); }
.media-upload-progress progress { display: block; width: 100%; height: 8px; accent-color: var(--brand-primary); }
</style>
