<script setup lang="ts">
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
useHead({ title: 'Вход в управление', meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
onMounted(async () => {
  try { setupRequired.value = (await $fetch<InstallationPublic>('/internal/installation', { retry: 0 })).required }
  catch { setupRequired.value = true }
  ready.value = true
})

async function submit() {
  if (!ready.value || pending.value) return
  pending.value = true
  error.value = ''
  try {
    await $fetch('/api/auth/login', { method: 'POST', body: { login: login.value, password: password.value } })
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
      <AdminPageHeader title="Вход в управление" description="Для администраторов сервиса." />
      <form class="editor-content" @submit.prevent="submit">
        <label class="field"><span class="field-label">Логин</span><input v-model="login" class="ui-input" autocomplete="username" required maxlength="100" :disabled="!ready" placeholder="Введите логин"></label>
        <BasePasswordField v-model="password"  label="Пароль" autocomplete="current-password" required maxlength="128" :disabled="!ready" placeholder="Введите пароль" />
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseButton type="submit" :disabled="!ready || pending">{{ pending ? 'Входим…' : 'Войти' }}</BaseButton>
      </form>
    </section>
  </main>
</template>
