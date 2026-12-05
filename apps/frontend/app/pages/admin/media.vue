<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { Trash2 } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
definePageMeta({ layout: 'admin' })
interface Asset { id: string, creator_id: string, kind: string, size: number, expires_at: string }
const items = ref<Asset[]>([])
const error = ref('')
const loading = ref(false)
const removing = ref(false)
const listError = ref('')
const selected = ref<string | null>(null)
const dialog = ref(false)
async function load() {
  if (loading.value) return
  loading.value = true; listError.value = ''
  try { items.value = await $fetch<Asset[]>('/api/admin/media') }
  catch { listError.value = 'Не удалось загрузить список.' }
  finally { loading.value = false }
}
onMounted(load)
async function remove() {
  if (!selected.value || removing.value || loading.value) return
  removing.value = true; error.value = ''
  try { await $fetch('/api/admin/media/' + selected.value, { method: 'DELETE' }); await load() }
  catch { error.value = 'Не удалось удалить файл.' }
  finally { removing.value = false; dialog.value = false; selected.value = null }
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Мультимедиа" description="Последние 100 временных файлов. Содержимое приватных файлов не показывается." />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content">
      <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
      <BaseButton v-if="listError" variant="secondary" :disabled="loading || removing" @click="load">Повторить загрузку</BaseButton>
      <p v-if="loading" role="status">Загрузка файлов…</p>
      <p v-else-if="!listError && !items.length">Файлов пока нет.</p>
      <article v-for="item in items" :key="item.id" class="admin-record"><div><strong>{{ item.kind }} · {{ Math.ceil(item.size / 1024) }} КБ</strong><small>{{ item.id }}</small></div><BaseButton icon-only variant="ghost" aria-label="Удалить" title="Удалить" :disabled="loading || removing || !!listError" @click="selected = item.id; dialog = true"><Trash2 :size="18" aria-hidden="true" /></BaseButton></article>
    </section>
    <BaseDialog v-model="dialog" title="Удаление файла"><p>Удалить временный файл без возможности восстановления?</p><BaseButton :loading="removing" @click="remove">Подтвердить</BaseButton><BaseButton variant="secondary" :disabled="removing" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
