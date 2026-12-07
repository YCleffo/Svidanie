<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage, AuditEvent } from '#shared/types/admin'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Журнал изменений' })
const result = ref<AdminPage<AuditEvent> | null>(null)
const offset = ref(0)
const pageSize = ref(15)
const error = ref('')
const loading = ref(false)
const labels: Record<string, string> = { 'creator.sessions_revoked': 'Выход пользователя', 'creator.all_sessions_revoked': 'Массовый выход пользователей', 'account.password_reset': 'Сброшен пароль администратора', 'account.password_changed': 'Изменён пароль администратора', 'account.updated': 'Изменён администратор', 'account.deleted': 'Удалён администратор', 'account.created': 'Создан администратор', 'account.disabled': 'Доступ отключён', 'account.enabled': 'Доступ включён', 'category.created': 'Создана категория', 'category.updated': 'Изменена категория', 'template.created': 'Создан шаблон', 'template.updated': 'Изменён черновик', 'template.published': 'Опубликован шаблон', 'template.unpublished': 'Шаблон снят с публикации', 'branding.updated': 'Изменён бренд' }
async function load() {
  if (loading.value) return
  loading.value = true; error.value = ''
  try { result.value = await $fetch<AdminPage<AuditEvent>>('/api/admin/audit', { query: { offset: offset.value, limit: pageSize.value } }) }
  catch { error.value = 'Не удалось загрузить журнал.' }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Журнал изменений" :refresh="load" :refreshing="loading" refresh-label="Обновить" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseButton v-if="error" variant="secondary" :disabled="loading" @click="load">Повторить загрузку</BaseButton>
    <p v-if="loading" role="status">Загрузка журнала…</p>
    <section v-if="result && !error" class="editor-panel editor-content">
      <p>Всего: {{ result.total }}</p>
      <p v-if="!loading && !result.items.length">Записей пока нет.</p>
      <article v-for="event in result.items" :key="event.id" class="admin-record">
        <div><strong>{{ labels[event.action] || event.action }}</strong><small>{{ event.actor_login }} · {{ event.detail }}</small></div>
        <time :datetime="event.created_at">{{ new Date(event.created_at).toLocaleString('ru-RU') }}</time>
      </article>
      <BasePagination :total="result.total" :offset="offset" :limit="pageSize" :disabled="loading || !!error" label="Страницы" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
  </main>
</template>
