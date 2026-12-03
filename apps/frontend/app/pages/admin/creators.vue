<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage, CreatorSummary } from '#shared/types/admin'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Пользователи' })
const data = ref<AdminPage<CreatorSummary>>({ items: [], total: 0 })
const offset = ref(0)
const search = ref('')
const busy = ref(false)
const error = ref('')
const listError = ref('')
const success = ref('')
const dialog = ref(false)
const target = ref<CreatorSummary | null>(null)
async function load() {
  if (busy.value) return
  busy.value = true; listError.value = ''
  try { data.value = await $fetch('/api/admin/creators', { query: { limit: 30, offset: offset.value, creator_id: search.value.trim() || undefined } }) }
  catch (caught) {
    const status = (caught as { statusCode?: number })?.statusCode
    listError.value = status === 422 ? 'Проверьте UUID пользователя.' : 'Не удалось загрузить пользователей. Повторите попытку.'
  }
  finally { busy.value = false }
}
onMounted(load)
async function revoke() {
  if (!target.value || busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await $fetch('/api/admin/creators/' + target.value.id + '/revoke-sessions', { method: 'POST' }); dialog.value = false; success.value = 'Сессии завершены.' }
  catch { error.value = 'Не удалось завершить сессии.' }
  finally { busy.value = false }
  await load()
}
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Пользователи</h1><p>Учётные записи создателей без доступа к личным посланиям и Telegram-данным.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <form class="editor-content" @submit.prevent="offset = 0; load()"><label class="field">UUID пользователя<input v-model="search" class="ui-input" placeholder="Все пользователи"></label><BaseButton type="submit" :disabled="busy">Найти</BaseButton></form>
      <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice><p v-if="!listError">Всего: {{ data.total }}</p><p v-if="busy" role="status">Загрузка…</p><p v-else-if="!listError && !data.items.length">Пользователей нет.</p>
      <article v-for="row in data.items" :key="row.id" class="admin-record"><div><strong>{{ row.id }}</strong><small>Открытки: {{ row.invitations }} · Заказы: {{ row.orders }} · Сессии: {{ row.active_sessions }}</small></div><BaseButton variant="secondary" :disabled="busy || !!listError || !row.active_sessions" @click="target = row; dialog = true">Завершить сессии</BaseButton></article>
      <div class="analytics-toolbar"><BaseButton variant="secondary" :disabled="busy || !!listError || offset === 0" @click="offset -= 30; load()">Назад</BaseButton><BaseButton variant="secondary" :disabled="busy || !!listError || offset + 30 >= data.total" @click="offset += 30; load()">Далее</BaseButton></div>
    </section>
    <BaseDialog v-model="dialog" title="Завершить сессии"><p>Пользователю потребуется войти заново. Открытки и платежи сохранятся.</p><BaseButton :loading="busy" @click="revoke">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
