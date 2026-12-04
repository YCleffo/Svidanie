<script setup lang="ts">
import { Pencil, Trash2 } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import type { AccountView, AdminAccount, AdminPage } from '#shared/types/admin'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Администраторы' })
const account = useState<AccountView | null>('admin-account', () => null)
const result = ref<AdminPage<AdminAccount> | null>(null)
const loading = ref(false)
const listError = ref('')
const offset = ref(0)
const pageSize = ref(15)
const login = ref('')
const password = ref('')
const pending = ref(false)
const error = ref('')
const success = ref('')
const dialog = ref(false)
const action = ref<'status' | 'edit' | 'delete'>('status')
const editLogin = ref('')
const editPassword = ref('')
const dialogError = ref('')
const selected = ref<AdminAccount | null>(null)
async function load() {
  if (loading.value) return
  loading.value = true; listError.value = ''
  try { result.value = await $fetch<AdminPage<AdminAccount>>('/api/admin/accounts', { query: { offset: offset.value, limit: pageSize.value } }) }
  catch { listError.value = 'Не удалось загрузить аккаунты.' }
  finally { loading.value = false }
}
onMounted(load)
async function create() {
  if (pending.value || loading.value) return
  pending.value = true; error.value = ''; success.value = ''
  try {
    await $fetch('/api/admin/accounts', { method: 'POST', body: { login: login.value, password: password.value } })
    login.value = ''; offset.value = 0; success.value = 'Администратор создан.'
    await load()
  } catch { error.value = 'Не удалось создать аккаунт. Проверьте логин и пароль.' }
  finally { password.value = ''; pending.value = false }
}
function confirm(row: AdminAccount, mode: 'status' | 'edit' | 'delete' = 'status') {
  if (!account.value || row.id === account.value.id || pending.value || loading.value) return
  selected.value = row
  action.value = mode
  editLogin.value = row.login
  editPassword.value = ''
  dialogError.value = ''
  dialog.value = true
}
async function change() {
  if (!selected.value || !account.value || selected.value.id === account.value.id || pending.value || loading.value) return
  pending.value = true; error.value = ''; success.value = ''
  try {
    const url = '/api/admin/accounts/' + selected.value.id
    if (action.value === 'edit') {
      await $fetch(url, { method: 'PUT', body: { login: editLogin.value, password: editPassword.value || null } })
      success.value = 'Администратор обновлён.'
    } else if (action.value === 'delete') {
      await $fetch(url, { method: 'DELETE' })
      if (result.value && result.value.items.length === 1) offset.value = Math.max(0, offset.value - pageSize.value)
      success.value = 'Администратор удалён.'
    } else {
      await $fetch(url, { method: 'PATCH', body: { active: !selected.value.active } })
      success.value = 'Статус изменён.'
    }
    dialog.value = false; editPassword.value = ''; await load()
  } catch { dialogError.value = 'Не удалось выполнить действие. Проверьте данные и повторите попытку.' }
  finally { pending.value = false }
}
</script>

<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Администраторы</h1><p>Управление доступом к административной панели.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <h2>Новый администратор</h2>
      <form class="editor-content" @submit.prevent="create">
        <label class="field"><span class="field-label">Новый логин</span><input v-model="login" class="ui-input" required maxlength="100" autocomplete="off"></label>
        <label class="field"><span class="field-label">Новый пароль</span><input v-model="password" class="ui-input" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label>
        <BaseButton type="submit" :disabled="pending || loading">Создать администратора</BaseButton>
      </form>
    </section>
    <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
    <BaseButton v-if="listError" variant="secondary" :disabled="loading || pending" @click="load">Повторить загрузку</BaseButton>
    <p v-if="loading" role="status">Загрузка аккаунтов…</p>
    <section v-if="result && !listError" class="editor-panel editor-content account-list">
      <h2>Аккаунты ({{ result.total }})</h2>
      <p v-if="!loading && !result.items.length">Аккаунтов пока нет.</p>
      <div v-for="row in result.items" :key="row.id" class="admin-record account-record">
        <div><strong>{{ row.login }}</strong><small>{{ row.active ? 'Активен' : 'Отключён' }}<template v-if="row.id === account?.id"> · вы</template></small></div>
        <div v-if="account && row.id !== account.id" class="account-actions">
          <BaseButton variant="ghost" :disabled="pending || loading" @click="confirm(row)">{{ row.active ? 'Отключить' : 'Включить' }}</BaseButton>
          <BaseButton variant="ghost" aria-label="Редактировать" title="Редактировать" :disabled="pending || loading" @click="confirm(row, 'edit')"><Pencil :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton variant="ghost" class="account-delete" aria-label="Удалить" title="Удалить" :disabled="pending || loading" @click="confirm(row, 'delete')"><Trash2 :size="17" aria-hidden="true" /></BaseButton>
        </div>
      </div>
      <BasePagination v-if="result.total > 15" :total="result.total" :offset="offset" :limit="pageSize" :disabled="loading || pending || !!listError" label="Страницы" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="dialog" :title="action === 'edit' ? 'Редактирование администратора' : action === 'delete' ? 'Удаление администратора' : 'Изменение доступа'">
      <form class="editor-content" @submit.prevent="change">
        <BaseNotice v-if="dialogError" kind="error">{{ dialogError }}</BaseNotice>
        <template v-if="action === 'edit'">
          <label class="field"><span class="field-label">Логин</span><input v-model="editLogin" class="ui-input" required maxlength="100" autocomplete="off"></label>
          <label class="field"><span class="field-label">Пароль (оставьте пустым, чтобы не менять)</span><input v-model="editPassword" class="ui-input" type="password" minlength="12" maxlength="128" autocomplete="new-password"></label>
          <p>При смене логина или пароля все сессии аккаунта будут завершены.</p>
        </template>
        <p v-else-if="selected && action === 'delete'">Удалить аккаунт {{ selected.login }} без возможности восстановления? Все его сессии будут завершены.</p>
        <p v-else-if="selected">{{ selected.active ? 'Отключить' : 'Включить' }} аккаунт {{ selected.login }}? При отключении все его сессии будут отозваны.</p>
        <BaseButton type="submit" :loading="pending">{{ action === 'edit' ? 'Сохранить' : 'Подтвердить' }}</BaseButton>
        <BaseButton variant="secondary" :disabled="pending" @click="dialog = false">Отмена</BaseButton>
      </form>
    </BaseDialog>
  </main>
</template>

<style scoped>
.account-list.editor-panel { padding: 10px; gap: 6px; }
.account-list > h2, .account-list > p { padding: 6px 12px; }
.account-list :deep(.base-pagination) { padding: 6px 12px; }
.account-record { flex-wrap: wrap; }
.account-record > .account-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; margin-left: auto; }
.account-actions .ui-button { min-height: 40px; padding-inline: 9px; }
.account-actions .account-delete { color: #a23748; }
@media (hover:hover) {
  .account-record:has(.account-actions button:hover:not(:disabled)) { background: color-mix(in srgb, var(--brand-primary) 3%, white); }
}
</style>