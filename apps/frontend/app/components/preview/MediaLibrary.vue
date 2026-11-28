<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
interface Asset { id: string, kind: 'image' | 'audio' | 'video', size: number, expires_at: string }
const items = ref<Asset[]>([])
const busy = ref(false)
const error = ref('')
const kind = ref<Asset['kind']>('image')
async function load() { items.value = await $fetch<Asset[]>('/api/media') }
onMounted(async () => { try { await load() } catch { error.value = 'Не удалось загрузить файлы.' } })
async function upload(event: Event) {
  const input = event.target
  if (!(input instanceof HTMLInputElement) || !input.files?.[0]) return
  const file = input.files[0]
  input.value = ''
  busy.value = true; error.value = ''
  try {
    await $fetch('/api/media/' + kind.value, { method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' } })
    await load()
  } catch { error.value = 'Не удалось обработать файл. Проверьте формат и размер.' }
  finally { busy.value = false }
}
async function remove(id: string) {
  try { await $fetch('/api/media/' + id, { method: 'DELETE' }); await load() }
  catch { error.value = 'Не удалось удалить файл.' }
}
</script>
<template>
  <section class="editor-panel editor-content">
    <h2>Мои медиа</h2>
    <p>Файлы приватные, временное хранение — 24 часа.</p>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <label class="field">Тип файла<select v-model="kind" class="ui-input" :disabled="busy"><option value="image">Фото / HEIC</option><option value="audio">Аудио</option><option value="video">Видео</option></select></label>
    <label class="field">Загрузить файл<input type="file" :accept="kind + '/*' + (kind === 'image' ? ',.heic,.heif' : '')" :disabled="busy" @change="upload"></label>
    <p v-if="busy" role="status">Обработка файла…</p>
    <article v-for="item in items" :key="item.id" class="editor-content">
      <div class="local-media-preview"><img v-if="item.kind === 'image'" :src="'/api/media/' + item.id + '/content'" alt="Фото"><audio v-else-if="item.kind === 'audio'" :src="'/api/media/' + item.id + '/content'" controls preload="metadata" /><video v-else :src="'/api/media/' + item.id + '/content'" controls playsinline preload="metadata" /></div>
      <small>{{ Math.ceil(item.size / 1024) }} КБ</small><BaseButton variant="secondary" :disabled="busy" @click="remove(item.id)">Удалить</BaseButton>
    </article>
  </section>
</template>
