<script setup lang="ts">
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
const login = ref('')
const password = ref('')
const pending = ref(false)
const error = ref('')
const success = ref('')
const dialog = ref(false)
const selected = ref<AdminAccount | null>(null)
async function load() {
  if (loading.value) return
  loading.value = true; listError.value = ''
  try { result.value = await $fetch<AdminPage<AdminAccount>>('/api/admin/accounts', { query: { offset: offset.value, limit: 30 } }) }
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
function confirm(row: AdminAccount) { selected.value = row; dialog.value = true }
async function change() {
  if (!selected.value || pending.value) return
  pending.value = true; error.value = ''; success.value = ''
  try {
    await $fetch('/api/admin/accounts/' + selected.value.id, { method: 'PATCH', body: { active: !selected.value.active } })
    dialog.value = false; success.value = 'Статус изменён.'; await load()
  } catch { error.value = 'Не удалось изменить статус.'; dialog.value = false }
  finally { pending.value = false }
}
async function move(delta: number) { if (loading.value || pending.value) return; offset.value = Math.max(0, offset.value + delta); await load() }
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
    <section v-if="result && !listError" class="editor-panel editor-content">
      <h2>Аккаунты ({{ result.total }})</h2>
      <p v-if="!loading && !result.items.length">Аккаунтов пока нет.</p>
      <div v-for="row in result.items" :key="row.id" class="admin-record">
        <div><strong>{{ row.login }}</strong><small>{{ row.active ? 'Активен' : 'Отключён' }}<template v-if="row.id === account?.id"> · вы</template></small></div>
        <BaseButton v-if="row.id !== account?.id" variant="secondary" :disabled="pending || loading" @click="confirm(row)">{{ row.active ? 'Отключить' : 'Включить' }}</BaseButton>
      </div>
      <div class="catalog-actions"><BaseButton variant="secondary" :disabled="loading || pending || offset === 0" @click="move(-30)">Назад</BaseButton><BaseButton variant="secondary" :disabled="loading || pending || offset + 30 >= result.total" @click="move(30)">Далее</BaseButton></div>
    </section>
    <BaseDialog v-model="dialog" title="Изменение доступа"><p v-if="selected">{{ selected.active ? 'Отключить' : 'Включить' }} аккаунт {{ selected.login }}? При отключении все его сессии будут отозваны.</p><BaseButton :loading="pending" @click="change">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
