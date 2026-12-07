<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import { Pencil, Trash2, KeyRound } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseCopyField from '~/components/ui/BaseCopyField.vue'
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
const discard = ref(false)
const action = ref<'status' | 'edit' | 'delete' | 'reset'>('status')
const editLogin = ref('')
const currentPassword = ref('')
const resetResult = ref<{ delivery: 'screen' | 'telegram', temporary_password: string | null, expires_at: string } | null>(null)
const resetVisible = computed({ get: () => !!resetResult.value, set: (open: boolean) => { if (!open) resetResult.value = null } })
const dialogError = ref('')
const selected = ref<AdminAccount | null>(null)
const editDirty = computed(() => dialog.value && action.value === 'edit' && (editLogin.value !== selected.value?.login))
useUnsavedChanges(() => !!login.value.trim() || !!password.value || editDirty.value)
function forceCloseDialog() {
  dialog.value = false
  discard.value = false
  currentPassword.value = ''
}
function closeAccountDialog() {
  if (pending.value) return
  if (editDirty.value) {
    discard.value = true
    return
  }
  forceCloseDialog()
}
const accountDialog = computed({ get: () => dialog.value, set: (value: boolean) => { if (!value && dialog.value) closeAccountDialog() } })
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
function confirm(row: AdminAccount, mode: 'status' | 'edit' | 'delete' | 'reset' = 'status') {
  if (!account.value || (row.id === account.value.id && mode !== 'edit') || pending.value || loading.value) return
  selected.value = row
  action.value = mode
  editLogin.value = row.login
  currentPassword.value = ''
  dialogError.value = ''
  discard.value = false
  dialog.value = true
}
async function change() {
  if (!selected.value || !account.value || (selected.value.id === account.value.id && action.value !== 'edit') || pending.value || loading.value) return
  pending.value = true; error.value = ''; success.value = ''
  try {
    const url = '/api/admin/accounts/' + selected.value.id
    if (action.value === 'edit') {
      const updated = await $fetch<AdminAccount>(url, { method: 'PUT', body: { login: editLogin.value, current_password: currentPassword.value } })
      success.value = 'Администратор обновлён.'
      if (selected.value.id === account.value.id && selected.value.login !== updated.login) {
        dialog.value = false
        currentPassword.value = ''
        account.value = null
        await navigateTo('/admin/login')
        return
      }
    } else if (action.value === 'delete') {
      await $fetch(url, { method: 'DELETE', body: { current_password: currentPassword.value } })
      if (result.value && result.value.items.length === 1) offset.value = Math.max(0, offset.value - pageSize.value)
      success.value = 'Администратор удалён.'
    } else if (action.value === 'reset') {
      const reset = await $fetch<NonNullable<typeof resetResult.value>>(url + '/reset-password', { method: 'POST', retry: 0, body: { current_password: currentPassword.value } })
      dialog.value = false
      await nextTick()
      resetResult.value = reset
      success.value = 'Пароль сброшен. Старые сессии завершены.'
    } else {
      await $fetch(url, { method: 'PATCH', body: { active: !selected.value.active, current_password: currentPassword.value } })
      success.value = 'Статус изменён.'
    }
    dialog.value = false; currentPassword.value = ''; await load()
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    dialogError.value = status === 401 ? 'Неверный текущий пароль.' : status === 503 ? 'Telegram недоступен. Пароль не изменён.' : 'Не удалось выполнить действие. Проверьте данные и повторите попытку.'
  }
  finally { currentPassword.value = ''; pending.value = false }
}
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Администраторы" :refresh="load" :refreshing="loading" :refresh-disabled="pending" refresh-label="Обновить" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <h2>Новый администратор</h2>
      <form class="editor-content form-inline" @submit.prevent="create">
        <label class="field"><span class="field-label">Новый логин</span><input v-model="login" class="ui-input" required maxlength="100" autocomplete="off" placeholder="Например, admin"></label>
        <BasePasswordField v-model="password"  label="Новый пароль" required minlength="12" maxlength="128" autocomplete="new-password" placeholder="Не менее 12 символов" />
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
        <div><strong>{{ row.login }}</strong><small>{{ row.active ? 'Активен' : 'Отключён' }}<template v-if="row.id === account?.id"> · вы</template><template v-if="row.must_change_password"> · требуется смена пароля</template><template v-if="row.telegram_linked"> · Telegram привязан</template></small></div>
        <div v-if="account" class="account-actions">
          <BaseButton v-if="row.id !== account.id" variant="ghost" :disabled="pending || loading" @click="confirm(row)">{{ row.active ? 'Отключить' : 'Включить' }}</BaseButton>
          <BaseButton icon-only variant="ghost" aria-label="Редактировать" title="Редактировать" :disabled="pending || loading" @click="confirm(row, 'edit')"><Pencil :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton v-if="row.id !== account.id" icon-only variant="ghost" aria-label="Сбросить пароль" title="Сбросить пароль" :disabled="pending || loading || !row.active" @click="confirm(row, 'reset')"><KeyRound :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton v-if="row.id !== account.id" icon-only variant="ghost" class="account-delete" aria-label="Удалить" title="Удалить" :disabled="pending || loading" @click="confirm(row, 'delete')"><Trash2 :size="17" aria-hidden="true" /></BaseButton>
        </div>
      </div>
      <BasePagination :total="result.total" :offset="offset" :limit="pageSize" :disabled="loading || pending || !!listError" label="Страницы" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="accountDialog" :close-disabled="pending" :title="action === 'edit' ? 'Редактирование администратора' : action === 'delete' ? 'Удаление администратора' : action === 'reset' ? 'Сброс пароля' : 'Изменение доступа'">
      <form class="editor-content" :inert="pending" @submit.prevent="change">
        <BaseNotice v-if="dialogError" kind="error">{{ dialogError }}</BaseNotice>
        <template v-if="action === 'edit'">
          <label class="field"><span class="field-label">Логин</span><input v-model="editLogin" class="ui-input" required maxlength="100" autocomplete="off" placeholder="Введите логин"></label>
          <p>При смене логина все сессии аккаунта будут завершены.</p>
        </template>
        <p v-else-if="selected && action === 'delete'">Удалить аккаунт {{ selected.login }} без возможности восстановления? Все его сессии будут завершены.</p>
        <p v-else-if="selected && action === 'reset'">Сбросить пароль {{ selected.login }}? {{ selected.telegram_linked ? 'Временный пароль будет отправлен в привязанный Telegram.' : 'Временный пароль будет показан один раз на сайте.' }} Срок действия — 24 часа. При входе его необходимо изменить.</p>
        <p v-else-if="selected">{{ selected.active ? 'Отключить' : 'Включить' }} аккаунт {{ selected.login }}? При отключении все его сессии будут отозваны.</p>
        <BasePasswordField v-model="currentPassword" label="Ваш текущий пароль" autocomplete="current-password" required :disabled="pending" />
        <template v-if="discard">
          <p role="alert">Закрыть без сохранения изменений?</p>
          <BaseButton variant="secondary" @click="discard = false">Продолжить редактирование</BaseButton>
          <BaseButton @click="forceCloseDialog">Не сохранять</BaseButton>
        </template>
        <template v-else>
          <BaseButton type="submit" :loading="pending" :disabled="!currentPassword">{{ action === 'edit' ? 'Сохранить' : 'Подтвердить' }}</BaseButton>
          <BaseButton variant="secondary" :disabled="pending" @click="closeAccountDialog">Отмена</BaseButton>
        </template>
      </form>
    </BaseDialog>
    <BaseDialog v-model="resetVisible" title="Временный пароль">
      <template v-if="resetResult">
        <p v-if="resetResult.delivery === 'telegram'">Временный пароль отправлен в привязанный Telegram администратора.</p>
        <template v-else-if="resetResult.temporary_password">
          <BaseNotice kind="info">Скопируйте пароль сейчас. После закрытия окна он больше не будет показан.</BaseNotice>
          <BaseCopyField label="Временный пароль" :value="resetResult.temporary_password" />
        </template>
        <p>Действует до {{ new Date(resetResult.expires_at).toLocaleString('ru-RU') }}. При входе требуется смена пароля.</p>
        <BaseButton @click="resetVisible = false">Готово</BaseButton>
      </template>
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
</style>