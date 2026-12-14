<script setup lang="ts">
import type { AccountView } from '#shared/types/admin'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { InstallationPublic } from '#shared/types/installation'

const { branding, displayName } = useBranding()
const login = ref('')
const password = ref('')
const pending = ref(false)
const ready = ref(false)
const setupRequired = useState<boolean>('installation-required', () => true)
const error = ref('')
const forcedChange = ref(false)
const newPassword = ref('')
const repeatPassword = ref('')
const notice = ref('')
async function leaveForced() {
  if (pending.value) return
  pending.value = true
  try {
    await $fetch('/api/auth/logout', { method: 'POST' })
    forcedChange.value = false; password.value = ''; newPassword.value = ''; repeatPassword.value = ''; error.value = ''
  } catch { error.value = '\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0437\u0430\u0432\u0435\u0440\u0448\u0438\u0442\u044c \u0441\u0435\u0441\u0441\u0438\u044e.' }
  finally { pending.value = false }
}
useHead({ title: 'Вход в управление', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
onMounted(async () => {
  try { setupRequired.value = (await $fetch<InstallationPublic>('/internal/installation', { retry: 0 })).required }
  catch { setupRequired.value = true }
  try {
    const account = await $fetch<AccountView | null>('/api/auth/session', { retry: 0 })
    if (account?.must_change_password) {
      forcedChange.value = true
      login.value = account.login
    }
  } catch { /* The login form can still submit if the session check is unavailable. */ }
  ready.value = true
})

async function submit() {
  if (!ready.value || pending.value) return
  pending.value = true
  error.value = ''
  try {
    if (forcedChange.value) {
      if (newPassword.value !== repeatPassword.value) { error.value = 'Пароли не совпадают.'; return }
      await $fetch('/api/auth/change-password', { method: 'POST', body: { current_password: password.value, new_password: newPassword.value } })
      forcedChange.value = false; password.value = ''; newPassword.value = ''; repeatPassword.value = ''
      notice.value = 'Пароль изменён. Войдите с новым паролем.'
      return
    }
    const result = await $fetch<AccountView>('/api/auth/login', { method: 'POST', body: { login: login.value, password: password.value } })
    if (result.must_change_password) { forcedChange.value = true; password.value = ''; return }
    password.value = ''
    await navigateTo(setupRequired.value ? '/admin/setup' : '/admin')
  } catch {
    error.value = 'Не удалось войти. Проверьте данные или повторите позже.'
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <main class="site-shell auth-shell admin-auth-shell">
    <NuxtLink v-if="!setupRequired" to="/" class="back-link">На главную</NuxtLink>
    <section class="editor-panel editor-content">
      <div class="brand brand-centered"><img v-if="branding.logoUrl" :src="branding.logoUrl" :alt="displayName" class="brand-icon" width="88" height="88"><strong v-else class="brand-name">{{ displayName }}</strong></div>
      <AdminPageHeader :title="forcedChange ? 'Смена пароля' : 'Вход в управление'" :description="forcedChange ? 'Установите новый пароль для продолжения.' : 'Для администраторов сервиса.'" />
      <form class="editor-content" @submit.prevent="submit">
        <BaseNotice v-if="notice" kind="success">{{ notice }}</BaseNotice>
        <label v-if="!forcedChange" class="field"><span class="field-label">Логин</span><input v-model="login" class="ui-input" autocomplete="username" required maxlength="100" :disabled="!ready" placeholder="Введите логин"></label>
        <BasePasswordField v-model="password" :label="forcedChange ? 'Временный пароль' : 'Пароль'" autocomplete="current-password" required maxlength="128" :disabled="!ready" placeholder="Введите пароль" />
        <template v-if="forcedChange">
          <BasePasswordField v-model="newPassword" label="Новый пароль" minlength="12" maxlength="128" autocomplete="new-password" required />
          <BasePasswordField v-model="repeatPassword" label="Повторите новый пароль" minlength="12" maxlength="128" autocomplete="new-password" required />
        </template>
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseButton type="submit" :disabled="!ready || pending">{{ pending ? 'Проверяем…' : forcedChange ? 'Сохранить новый пароль' : 'Войти' }}</BaseButton>
        <BaseButton v-if="forcedChange" variant="secondary" :disabled="pending" @click="leaveForced">\u0412\u0435\u0440\u043d\u0443\u0442\u044c\u0441\u044f \u043a\u043e \u0432\u0445\u043e\u0434\u0443</BaseButton>
      </form>
    </section>
  </main>
</template>
