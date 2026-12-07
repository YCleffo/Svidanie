<script setup lang="ts">
import { Trash2, Image, Music2, Video } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import LocalMediaPreview from './LocalMediaPreview.vue'
import { mediaLimits, validateMedia, type MediaKind } from '#shared/utils/media-preview'
interface Asset { id: string, kind: MediaKind, size: number, expires_at: string }
const items = ref<Asset[]>([])
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const uploadError = ref('')
const success = ref('')
const progress = ref<number | null>(null)
const processing = ref(false)
const filename = ref('')
const pending = shallowRef<{ file: File, kind: MediaKind, key: string } | null>(null)
const removeTarget = ref<Asset | null>(null)
const removeOpen = ref(false)
const labels = { image: 'Фото', audio: 'Аудио', video: 'Видео' }
const icons = { image: Image, audio: Music2, video: Video }
let active: XMLHttpRequest | null = null
let disposed = false
async function load() { items.value = await $fetch<Asset[]>('/api/media', { retry: 0, timeout: 15000 }) }
onMounted(async () => { try { await load() } catch { error.value = 'Не удалось загрузить файлы.' } finally { loading.value = false } })
onBeforeUnmount(() => { disposed = true; active?.abort() })
function choose(file: File, kind: MediaKind) {
  if (busy.value || loading.value) return
  uploadError.value = ''; success.value = ''; pending.value = null
  const heic = kind === 'image' && /\.(heic|heif)$/i.test(file.name)
  if (validateMedia(file, kind) && !(heic && file.size > 0 && file.size <= mediaLimits.image)) {
    uploadError.value = 'Формат или размер файла не поддерживается.'
    return
  }
  pending.value = { file, kind, key: crypto.randomUUID() }
  void upload()
}
function send(item: NonNullable<typeof pending.value>) {
  return new Promise<Asset>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    active = xhr
    xhr.open('POST', '/api/media/' + item.kind)
    xhr.timeout = 120000
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.setRequestHeader('Idempotency-Key', item.key)
    xhr.upload.onprogress = event => {
      if (event.lengthComputable) progress.value = Math.min(100, Math.round(event.loaded / event.total * 100))
    }
    xhr.upload.onload = () => { progress.value = 100; processing.value = true }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try { const asset = JSON.parse(xhr.responseText) as Asset; if (!asset.id) throw new Error(); resolve(asset) } catch { reject(new Error('response')) }
      } else reject(new Error(String(xhr.status)))
    }
    xhr.onerror = () => reject(new Error('network'))
    xhr.ontimeout = () => reject(new Error('timeout'))
    xhr.onabort = () => reject(new Error('abort'))
    xhr.send(item.file)
  })
}
async function upload() {
  const item = pending.value
  if (!item || busy.value || disposed) return
  busy.value = true; uploadError.value = ''; success.value = ''; filename.value = item.file.name; progress.value = 0; processing.value = false
  try {
    const asset = await send(item)
    if (disposed) return
    items.value = [asset, ...items.value.filter(row => row.id !== asset.id)]
    pending.value = null
    success.value = 'Файл загружен.'
    try { await load(); error.value = '' } catch { error.value = 'Не удалось обновить список файлов.' }
  } catch (caught) {
    if (disposed) return
    const code = (caught as Error).message
    uploadError.value = code === '409' ? 'Лимит медиатеки исчерпан или файл недоступен.' : code === '429' ? 'Сервер занят. Повторите загрузку.' : ['413', '415', '422'].includes(code) ? 'Формат или размер файла не поддерживается.' : code === '401' ? 'Войдите заново.' : code === '403' ? 'Загрузка недоступна.' : 'Не удалось загрузить файл. Повторите попытку.'
    if (['409', '413', '415', '422', '401', '403'].includes(code)) pending.value = null
  } finally { active = null; busy.value = false; progress.value = null; processing.value = false }
}
function confirmRemove(item: Asset) {
  if (busy.value) return
  removeTarget.value = item; removeOpen.value = true; error.value = ''
}
async function remove() {
  if (busy.value || !removeTarget.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    await $fetch('/api/media/' + removeTarget.value.id, { method: 'DELETE', retry: 0, timeout: 15000 })
    items.value = items.value.filter(row => row.id !== removeTarget.value?.id)
    removeOpen.value = false
    success.value = 'Файл удалён.'
  } catch { error.value = 'Не удалось удалить файл. Возможно, он используется в открытке.' }
  finally { busy.value = false }
}
function size(value: number) { return value < 1024 * 1024 ? Math.ceil(value / 1024) + ' КБ' : (value / 1024 / 1024).toFixed(1) + ' МБ' }
</script>
<template>
  <section class="editor-panel editor-content media-library">
    <h2>Мои медиа</h2>
    <p>Неиспользуемые файлы хранятся 24 часа.</p>
    <MediaPicker :media="null" :error="uploadError" allow-heic server-upload :disabled="busy || loading" :progress="progress" :processing="processing" :filename="filename" @select="choose" />
    <BaseButton v-if="pending && !busy" variant="secondary" @click="upload">Повторить загрузку</BaseButton>
    <BaseNotice v-if="error && !removeOpen" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="loading" role="status">Загрузка файлов…</p>
    <p v-else-if="!items.length && !error">Файлов пока нет.</p>
    <div v-else class="media-library-grid">
      <article v-for="item in items" :key="item.id" class="media-library-item">
        <LocalMediaPreview image-alt="Фото" :media="{ id: item.id, kind: item.kind, url: '/api/media/' + item.id + '/content', name: labels[item.kind] }" />
        <div class="media-library-item-meta">
          <component :is="icons[item.kind]" :size="17" aria-hidden="true" />
          <span>{{ labels[item.kind] }} · {{ size(item.size) }}</span>
          <BaseButton icon-only variant="ghost" :disabled="busy" aria-label="Удалить" title="Удалить" @click="confirmRemove(item)"><Trash2 :size="18" aria-hidden="true" /></BaseButton>
        </div>
      </article>
    </div>
    <BaseDialog v-model="removeOpen" title="Удалить файл?" :close-disabled="busy">
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseButton :loading="busy" @click="remove">Удалить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="removeOpen = false">Отмена</BaseButton>
    </BaseDialog>
  </section>
</template>
<style scoped>
.media-library-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 12px; align-items: start; }
.media-library-item { min-width: 0; display: grid; gap: 8px; padding: 10px; border: 1px solid var(--line); border-radius: var(--ui-control-radius); }
.media-library-item :deep(img) { width: 100%; max-height: 240px; object-fit: contain; }
.media-library-item-meta { display: flex; align-items: center; gap: 8px; color: var(--muted); font-size: .85rem; }
.media-library-item-meta span { flex: 1; min-width: 0; }
</style>
