<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage, AuditEvent } from '#shared/types/admin'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Журнал изменений' })
const result = ref<AdminPage<AuditEvent> | null>(null)
const offset = ref(0)
const error = ref('')
const loading = ref(false)
const labels: Record<string, string> = { 'account.created': 'Создан администратор', 'account.disabled': 'Доступ отключён', 'account.enabled': 'Доступ включён', 'category.created': 'Создана категория', 'category.updated': 'Изменена категория', 'template.created': 'Создан шаблон', 'template.updated': 'Изменён черновик', 'template.published': 'Опубликован шаблон', 'template.unpublished': 'Шаблон снят с публикации', 'branding.updated': 'Изменён бренд' }
async function load() {
  if (loading.value) return
  loading.value = true; error.value = ''
  try { result.value = await $fetch<AdminPage<AuditEvent>>('/api/admin/audit', { query: { offset: offset.value, limit: 30 } }) }
  catch { error.value = 'Не удалось загрузить журнал.' }
  finally { loading.value = false }
}
onMounted(load)
async function move(delta: number) { if (loading.value) return; offset.value = Math.max(0, offset.value + delta); await load() }
</script>

<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Журнал изменений</h1><p>История административных действий с момента запуска журнала.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseButton v-if="error" variant="secondary" :disabled="loading" @click="load">Повторить загрузку</BaseButton>
    <p v-if="loading" role="status">Загрузка журнала…</p>
    <section v-if="result && !error" class="editor-panel editor-content">
      <p v-if="!loading && !result.items.length">Записей пока нет.</p>
      <article v-for="event in result.items" :key="event.id" class="admin-record">
        <div><strong>{{ labels[event.action] || event.action }}</strong><small>{{ event.actor_login }} · {{ event.detail }}</small></div>
        <time :datetime="event.created_at">{{ new Date(event.created_at).toLocaleString('ru-RU') }}</time>
      </article>
      <div class="catalog-actions"><BaseButton variant="secondary" :disabled="loading || offset === 0" @click="move(-30)">Назад</BaseButton><BaseButton variant="secondary" :disabled="loading || offset + 30 >= result.total" @click="move(30)">Далее</BaseButton></div>
    </section>
  </main>
</template>
