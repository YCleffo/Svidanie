<script setup lang="ts">
import { Link2, Unlink, Send, KeyRound } from '@lucide/vue'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import type { AccountView, AdminTelegramLink } from '#shared/types/admin'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Мой профиль' })
const account = useState<AccountView | null>('admin-account', () => null)
const state = ref<AdminTelegramLink | null>(null)
const busy = ref(false)
const loading = ref(false)
const error = ref('')
const success = ref('')
const url = ref('')
const dialog = ref(false)
const action = ref<'link' | 'unlink'>('link')
const password = ref('')
const passwordDialog = ref(false)
const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const passwordError = ref('')
watch(passwordDialog, open => { if (!open) { currentPassword.value = ''; newPassword.value = ''; confirmPassword.value = ''; passwordError.value = '' } })
async function changeOwnPassword() {
  if (busy.value || !currentPassword.value || newPassword.value.length < 12) return
  if (newPassword.value !== confirmPassword.value) { passwordError.value = 'Пароли не совпадают.'; return }
  busy.value = true; passwordError.value = ''
  try {
    await $fetch('/api/auth/change-password', { method: 'POST', body: { current_password: currentPassword.value, new_password: newPassword.value } })
    passwordDialog.value = false
    account.value = null
    await navigateTo('/admin/login')
  } catch { passwordError.value = 'Не удалось изменить пароль. Проверьте текущий пароль и выберите новый.' }
  finally { currentPassword.value = ''; busy.value = false }
}
const options = { retry: 0, timeout: 10000 } as const
let timer: ReturnType<typeof setInterval> | undefined
let disposed = false

function stop() {
  if (timer) clearInterval(timer)
  timer = undefined
}
function apply(value: AdminTelegramLink) {
  if (state.value?.request_id !== value.request_id) url.value = ''
  state.value = value
  if (value.status === 'pending' && !timer && !disposed) timer = setInterval(load, 3000)
  if (value.status !== 'pending') stop()
}
async function load() {
  if (loading.value || busy.value || disposed) return
  loading.value = true
  try {
    apply(await $fetch<AdminTelegramLink>('/api/auth/telegram', options))
    error.value = ''
  } catch {
    error.value = 'Не удалось проверить привязку. Повторите запрос.'
    stop()
  } finally { loading.value = false }
}
function open(mode: 'link' | 'unlink') {
  password.value = ''; action.value = mode; dialog.value = true; error.value = ''; success.value = ''
}
watch(dialog, value => { if (!value) password.value = '' })
async function submit() {
  if (busy.value || loading.value || !password.value) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { password: password.value }
  password.value = ''
  try {
    if (action.value === 'unlink') {
      apply(await $fetch<AdminTelegramLink>('/api/auth/telegram/unlink', { ...options, method: 'POST', body }))
      success.value = 'Telegram отвязан.'
    } else {
      const result = await $fetch<{ url: string, request_id: string }>('/api/auth/telegram/challenge', { ...options, method: 'POST', body })
      const target = new URL(result.url)
      if (target.origin !== 'https://t.me' || !/^\/[A-Za-z0-9_]+$/.test(target.pathname)) throw new Error('Invalid Telegram URL')
      if (state.value) apply({ ...state.value, request_id: result.request_id, status: 'pending', candidate_id: null, candidate_username: null })
      url.value = target.href
    }
    dialog.value = false
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    error.value = status === 401 ? 'Неверный пароль или учётная запись временно заблокирована.' : 'Не удалось выполнить действие. Повторите запрос.'
  } finally { busy.value = false }
}
async function finish(cancel = false) {
  const id = state.value?.request_id
  if (!id || busy.value || loading.value) return
  busy.value = true; error.value = ''; success.value = ''
  try {
    if (cancel) {
      await $fetch('/api/auth/telegram/cancel', { ...options, method: 'POST', body: { request_id: id } })
      url.value = ''
    } else {
      apply(await $fetch<AdminTelegramLink>('/api/auth/telegram/confirm', { ...options, method: 'POST', body: { request_id: id } }))
      success.value = 'Telegram успешно привязан.'
    }
  } catch (caught) {
    error.value = (caught as { statusCode?: number }).statusCode === 409
      ? 'Запрос истёк, изменился или этот Telegram уже привязан к другому администратору.'
      : 'Не удалось завершить действие. Повторите запрос.'
  } finally {
    busy.value = false
    if (cancel) await load()
  }
}
onMounted(load)
onBeforeUnmount(() => { disposed = true; stop() })
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Мой профиль" :refresh="load" :refreshing="loading" :refresh-disabled="busy" refresh-label="Обновить статус" />
    <section class="editor-panel editor-content">
      <h2>Учётная запись</h2>
      <div class="profile-account-row"><p>{{ account?.login }} · Администратор</p><BaseButton variant="secondary" :disabled="busy" @click="passwordDialog = true"><KeyRound :size="17" aria-hidden="true" />Изменить пароль</BaseButton></div>
    </section>
    <section class="editor-panel editor-content">
      <div class="profile-telegram-heading">
        <Send :size="22" aria-hidden="true" /><div><h2>Telegram</h2><small>Вход остаётся по паролю.</small></div>
      </div>
      <BaseNotice v-if="error && !dialog" kind="error">{{ error }}</BaseNotice>
      <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
      <p v-if="!state && loading" role="status">Проверяем привязку…</p>
      <template v-if="state">
        <p v-if="state.telegram_id !== null"><strong>Привязан:</strong> {{ state.username ? '@' + state.username : 'Telegram' }} (ID {{ state.telegram_id }})</p>
        <p v-else>Telegram не привязан.</p>
        <BaseNotice v-if="!state.available" kind="info">Telegram сейчас недоступен. Отвязка остаётся доступной.</BaseNotice>
        <template v-if="state.status === 'pending'">
          <p role="status">Подтвердите в боте (5 мин).</p>
          <a v-if="url" :href="url" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--primary">Открыть Telegram</a>
          <BaseButton variant="secondary" :disabled="busy || loading" @click="finish(true)">Отменить запрос</BaseButton>
        </template>
        <template v-else-if="state.status === 'confirmed'">
          <p>Подтверждён Telegram: {{ state.candidate_username ? '@' + state.candidate_username : 'Telegram' }} (ID {{ state.candidate_id }}). Проверьте аккаунт перед сохранением.</p>
          <BaseButton :disabled="busy || loading || !state.available" @click="finish()">Завершить привязку</BaseButton>
          <BaseButton variant="secondary" :disabled="busy || loading" @click="finish(true)">Отменить запрос</BaseButton>
        </template>
        <BaseButton v-if="state.available && state.status !== 'confirmed'" variant="secondary" :disabled="busy || loading" @click="open('link')"><Link2 :size="18" aria-hidden="true" />{{ state.status === 'pending' ? 'Новый запрос' : state.telegram_id !== null ? 'Перепривязать Telegram' : 'Привязать Telegram' }}</BaseButton>
        <BaseButton v-if="state.telegram_id !== null" variant="secondary" :disabled="busy || loading" @click="open('unlink')"><Unlink :size="18" aria-hidden="true" />Отвязать Telegram</BaseButton>
      </template>
    </section>
    <BaseDialog v-model="passwordDialog" title="Изменить пароль" :close-disabled="busy">
      <form class="editor-content" @submit.prevent="changeOwnPassword">
        <BasePasswordField v-model="currentPassword" label="Текущий пароль" autocomplete="current-password" required :disabled="busy" />
        <BasePasswordField v-model="newPassword" label="Новый пароль" autocomplete="new-password" minlength="12" maxlength="128" required :disabled="busy" />
        <BasePasswordField v-model="confirmPassword" label="Повторите новый пароль" autocomplete="new-password" minlength="12" maxlength="128" required :disabled="busy" />
        <BaseNotice v-if="passwordError" kind="error">{{ passwordError }}</BaseNotice>
        <p>После смены пароля потребуется войти заново на всех устройствах.</p>
        <BaseButton type="submit" :loading="busy" :disabled="!currentPassword || newPassword.length < 12 || newPassword !== confirmPassword">Сохранить новый пароль</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="passwordDialog = false">Отмена</BaseButton>
      </form>
    </BaseDialog>
    <BaseDialog v-model="dialog" :title="action === 'unlink' ? 'Отвязать Telegram' : 'Подтвердить пароль'">
      <p>{{ action === 'unlink' ? 'Подтвердите отключение Telegram текущим паролем.' : 'Введите текущий пароль. Старая привязка сохранится до завершения новой.' }}</p>
      <form class="editor-content" @submit.prevent="submit">
        <BasePasswordField v-model="password" label="Текущий пароль" autocomplete="current-password" :disabled="busy" required />
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseButton type="submit" :loading="busy" :disabled="!password || loading">{{ action === 'unlink' ? 'Отвязать' : 'Продолжить' }}</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="dialog = false">Отмена</BaseButton>
      </form>
    </BaseDialog>
  </main>
</template>

<style scoped>
.profile-account-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.profile-telegram-heading { display: flex; align-items: center; gap: 12px; min-width: 0; }
.profile-telegram-heading > svg { flex: none; color: var(--brand-primary); }
.profile-telegram-heading > div { flex: 1; min-width: 0; }
.profile-telegram-heading h2 { margin: 0; font-size: 1.1rem; font-weight: 650; }
.profile-telegram-heading small { color: var(--muted); font-size: .85rem; display: block; margin-top: 4px; line-height: 1.5; }
</style>
