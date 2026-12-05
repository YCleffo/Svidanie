<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw, Search, Trash2 } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AdminPage } from '#shared/types/admin'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Мультимедиа' })
interface Asset { id: string, creator_id: string, kind: string, mime: string, size: number, expires_at: string }
const kindLabels: Record<string, string> = { image: 'Фото', audio: 'Аудио', video: 'Видео' }
const items = ref<Asset[]>([])
const total = ref(0)
const offset = ref(0)
const pageSize = ref(15)
const search = ref('')
const appliedSearch = ref('')
const kind = ref('')
const error = ref('')
const loading = ref(false)
const removing = ref(false)
const listError = ref('')
const selected = ref<string | null>(null)
const dialog = ref(false)
async function load() {
  if (loading.value) return
  loading.value = true; listError.value = ''
  try {
    const query = { limit: pageSize.value, offset: offset.value, search: appliedSearch.value || undefined, kind: kind.value || undefined, include_total: true }
    let result = await $fetch<AdminPage<Asset>>('/api/admin/media', { query })
    if (offset.value > 0 && offset.value >= result.total) {
      offset.value = Math.max(0, Math.floor((result.total - 1) / pageSize.value) * pageSize.value)
      if (result.total) result = await $fetch<AdminPage<Asset>>('/api/admin/media', { query: { ...query, offset: offset.value } })
    }
    items.value = result.items; total.value = result.total
  } catch { listError.value = 'Не удалось загрузить список.' }
  finally { loading.value = false }
}
onMounted(load)
function submitSearch() {
  if (loading.value || removing.value) return
  appliedSearch.value = search.value.trim()
  offset.value = 0
  void load()
}
async function remove() {
  if (!selected.value || removing.value || loading.value) return
  removing.value = true; error.value = ''
  try {
    await $fetch('/api/admin/media/' + selected.value, { method: 'DELETE' })
    await load()
  } catch { error.value = 'Не удалось удалить файл.' }
  finally { removing.value = false; dialog.value = false; selected.value = null }
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Мультимедиа" description="Загруженные файлы пользователей. Содержимое приватных файлов не показывается.">
      <template #actions><BaseButton icon-only variant="secondary" :loading="loading" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template>
    </AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content">
      <div class="media-toolbar">
        <label class="field">Тип файла<select v-model="kind" class="ui-input" :disabled="loading || removing" @change="offset = 0; load()"><option value="">Все</option><option value="image">Фото</option><option value="audio">Аудио</option><option value="video">Видео</option></select></label>
        <form class="admin-search-form" @submit.prevent="submitSearch">
          <label class="field">Поиск файла или пользователя<input v-model="search" class="ui-input" maxlength="100" placeholder="UUID, тип или формат"></label>
          <BaseButton icon-only type="submit" :loading="loading" :disabled="removing" aria-label="Найти" title="Найти"><Search :size="19" aria-hidden="true" /></BaseButton>
        </form>
      </div>
      <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
      <BaseButton v-if="listError" variant="secondary" :disabled="loading || removing" @click="load">Повторить загрузку</BaseButton>
      <p v-if="loading" role="status">Загрузка файлов…</p>
      <p v-else-if="!listError">Всего: {{ total }}</p>
      <p v-if="!loading && !listError && !items.length">Файлов пока нет.</p>
      <article v-for="item in items" :key="item.id" class="admin-record"><div><strong>{{ kindLabels[item.kind] ?? item.kind }} · {{ Math.ceil(item.size / 1024) }} КБ</strong><small>{{ item.id }} · {{ item.mime }}</small></div><BaseButton icon-only variant="ghost" aria-label="Удалить" title="Удалить" :disabled="loading || removing || !!listError" @click="selected = item.id; dialog = true"><Trash2 :size="18" aria-hidden="true" /></BaseButton></article>
      <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="loading || removing || !!listError" label="Страницы файлов" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="dialog" title="Удаление файла" :close-disabled="removing"><p>Удалить временный файл без возможности восстановления?</p><BaseButton :loading="removing" @click="remove">Подтвердить</BaseButton><BaseButton variant="secondary" :disabled="removing" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
<style scoped>
.media-toolbar { display: grid; grid-template-columns: minmax(140px, 200px) minmax(0, 1fr); gap: 12px; align-items: end; }
@media (max-width: 600px) { .media-toolbar { grid-template-columns: minmax(0, 1fr); } }
</style>
