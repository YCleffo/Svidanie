<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
definePageMeta({ layout: 'admin' })
interface Asset { id: string, creator_id: string, kind: string, size: number, expires_at: string }
const items = ref<Asset[]>([])
const error = ref('')
const selected = ref<string | null>(null)
const dialog = ref(false)
async function load() {
  try { items.value = await $fetch<Asset[]>('/api/admin/media') }
  catch { error.value = 'Не удалось загрузить список.' }
}
onMounted(load)
async function remove() {
  if (!selected.value) return
  try { await $fetch('/api/admin/media/' + selected.value, { method: 'DELETE' }); await load() }
  catch { error.value = 'Не удалось удалить файл.' }
  finally { dialog.value = false; selected.value = null }
}
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Мультимедиа</h1><p>Последние 100 временных файлов. Содержимое приватных файлов не показывается.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content">
      <p v-if="!items.length">Файлов пока нет.</p>
      <article v-for="item in items" :key="item.id" class="admin-record"><div><strong>{{ item.kind }} · {{ Math.ceil(item.size / 1024) }} КБ</strong><small>{{ item.id }}</small></div><BaseButton variant="secondary" @click="selected = item.id; dialog = true">Удалить</BaseButton></article>
    </section>
    <BaseDialog v-model="dialog" title="Удаление файла"><p>Удалить временный файл без возможности восстановления?</p><BaseButton @click="remove">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
