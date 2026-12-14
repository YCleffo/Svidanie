<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { Search, LogOut, ExternalLink } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import type { AdminPage, CreatorSummary } from '#shared/types/admin'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Пользователи' })
const data = ref<AdminPage<CreatorSummary>>({ items: [], total: 0 })
const offset = ref(0)
const pageSize = ref(15)
const search = ref('')
const appliedSearch = ref('')
const busy = ref(false)
const error = ref('')
const listError = ref('')
const success = ref('')
const dialog = ref(false)
const target = ref<CreatorSummary | null>(null)
const all = ref(false)
const password = ref('')
const reviewDate = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'short', timeStyle: 'short', timeZone: 'UTC' })
watch(dialog, open => { if (!open) { password.value = ''; target.value = null; all.value = false } })
async function load() {
  if (busy.value) return
  busy.value = true; listError.value = ''
  try { data.value = await $fetch('/api/admin/creators', { query: { limit: pageSize.value, offset: offset.value, q: appliedSearch.value || undefined } }) }
  catch { listError.value = 'Не удалось загрузить пользователей.' }
  finally { busy.value = false }
}
function find() {
  if (busy.value) return
  appliedSearch.value = search.value.trim()
  offset.value = 0
  void load()
}
function confirm(row?: CreatorSummary) {
  if (busy.value || listError.value) return
  target.value = row ?? null
  all.value = !row
  password.value = ''; error.value = ''; success.value = ''
  dialog.value = true
}
onMounted(load)
async function revoke() {
  if (busy.value || (!all.value && !target.value) || (all.value && !password.value)) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    if (all.value) {
      const result = await $fetch<{ revoked: number }>('/api/admin/creators/revoke-sessions', { method: 'POST', retry: 0, body: { current_password: password.value } })
      success.value = 'Завершено входов: ' + result.revoked
    } else {
      await $fetch('/api/admin/creators/' + target.value!.id + '/revoke-sessions', { method: 'POST', retry: 0 })
      success.value = 'Вход на всех устройствах завершён.'
    }
    dialog.value = false
  } catch (caught) {
    error.value = (caught as { statusCode?: number }).statusCode === 401 ? 'Неверный пароль или вход устарел.' : 'Не удалось выполнить выход.'
  } finally { password.value = ''; busy.value = false }
  if (!dialog.value) await load()
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Пользователи" :refresh="load" :refreshing="busy" refresh-label="Обновить">
      <template #actions>
        <BaseButton icon-only variant="secondary" :disabled="busy || !!listError" aria-label="Выйти всем пользователям" title="Выйти всем пользователям" @click="confirm()"><LogOut :size="19" aria-hidden="true" /></BaseButton>
      </template>
    </AdminPageHeader>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <form class="editor-content form-inline admin-search-form" @submit.prevent="find"><label class="field"><span class="field-label">Поиск пользователей</span><input v-model="search" class="ui-input" maxlength="128" placeholder="Имя, логин, @username или UUID"></label><BaseButton icon-only type="submit" :loading="busy" aria-label="Найти" title="Найти"><Search :size="19" aria-hidden="true" /></BaseButton></form>
      <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice><p v-if="!listError">Всего: {{ data.total }}</p><p v-if="busy" role="status">Загрузка…</p><p v-else-if="!listError && !data.items.length">Пользователей нет.</p>
      <article v-for="row in data.items" :key="row.id" class="admin-record creator-record">
        <div class="creator-info">
          <div class="creator-name"><strong>{{ row.display_name || row.username || 'Без имени' }}</strong><a v-if="row.username && /^[A-Za-z0-9_]{1,32}$/.test(row.username)" :href="'https://t.me/' + row.username" target="_blank" rel="noopener noreferrer" class="creator-username">@{{ row.username }}<ExternalLink :size="13" aria-hidden="true" /></a><span v-else-if="row.username" class="creator-username">@{{ row.username }}</span></div>
          <small class="creator-id">{{ row.id }}</small>
          <small v-if="row.review_login">
            Проверочный вход · {{ row.review_login }}
            <template v-if="row.review_expires_at && Date.parse(row.review_expires_at) > Date.now()"> · до {{ reviewDate.format(new Date(row.review_expires_at)) }} UTC</template>
            <template v-else> · закрыт</template>
          </small>
          <small>Открытки: {{ row.invitations }} · Заказы: {{ row.orders }} · Активных входов: {{ row.active_sessions }}</small>
        </div>
        <BaseButton icon-only variant="ghost" :disabled="busy || !!listError || !row.active_sessions" aria-label="Выйти со всех устройств" title="Выйти со всех устройств" @click="confirm(row)"><LogOut :size="18" aria-hidden="true" /></BaseButton>
      </article>
      <BasePagination :total="data.total" :offset="offset" :limit="pageSize" :disabled="busy || !!listError" label="Страницы" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="dialog" :title="all ? 'Выйти всем пользователям' : 'Выйти со всех устройств'" :close-disabled="busy">
      <form class="editor-content" @submit.prevent="revoke">
        <p v-if="all">Все пользователи выйдут из аккаунтов, независимо от поиска и страницы. Администраторы останутся в системе.</p>
        <p v-else>{{ target?.display_name || target?.username || 'Пользователь' }} должен будет войти заново.</p>
        <p>Открытки и платежи сохранятся.</p>
        <BasePasswordField v-if="all" v-model="password" label="Ваш текущий пароль" autocomplete="current-password" required :disabled="busy" />
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseButton type="submit" :loading="busy" :disabled="all && !password">Подтвердить</BaseButton><BaseButton variant="secondary" :disabled="busy" @click="dialog = false">Отмена</BaseButton>
      </form>
    </BaseDialog>
  </main>
</template>
<style scoped>
.creator-info { min-width: 0; display: grid; gap: 5px; }
.creator-name { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 10px; overflow-wrap: anywhere; }
.creator-username { color: var(--brand-primary); font-size: .9rem; }
a.creator-username { display: inline-flex; align-items: center; gap: 4px; text-decoration: underline; text-underline-offset: 3px; }
a.creator-username svg { flex: none; }
.creator-id { overflow-wrap: anywhere; font-family: ui-monospace, monospace; }
.creator-record > :deep(.ui-button) { flex: none; }
</style>
