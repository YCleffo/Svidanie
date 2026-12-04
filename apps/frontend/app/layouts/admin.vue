<script setup lang="ts">
import { LayoutDashboard, Palette, Users, History, Layers, LogOut, ExternalLink, Image, Mail, CreditCard } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AccountView } from '#shared/types/admin'

const { branding, displayName } = useBranding()
const account = useState<AccountView | null>('admin-account', () => null)
const pending = ref(true)
const error = ref('')
const route = useRoute()
const links = [
  { to: '/admin/community', label: 'Отзывы и партнёры', icon: Users },
  { to: '/admin', label: 'Обзор', icon: LayoutDashboard },
  { to: '/admin/branding', label: 'Настройки бренда', icon: Palette },
  { to: '/admin/accounts', label: 'Администраторы', icon: Users },
  { to: '/admin/creators', label: 'Пользователи', icon: Users },
  { to: '/admin/catalog', label: 'Шаблоны и категории', icon: Layers },
  { to: '/admin/payments', label: 'Платежи', icon: CreditCard },
  { to: '/admin/stars', label: 'Telegram Stars', icon: CreditCard },
  { to: '/admin/operations', label: 'Очереди и безопасность', icon: History },
  { to: '/admin/invitations', label: 'Открытки', icon: Mail },
  { to: '/admin/media', label: 'Мультимедиа', icon: Image },
  { to: '/admin/support', label: 'Поддержка', icon: Mail },
  { to: '/admin/metrica', label: 'Яндекс Метрика', icon: LayoutDashboard },
  { to: '/admin/legal', label: 'Юридические документы', icon: Layers },
  { to: '/admin/audit', label: 'Журнал изменений', icon: History },
]
useHead({ meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
async function verify() {
  pending.value = true
  error.value = ''
  try {
    account.value = await $fetch<AccountView>('/api/auth/me')
  } catch (caught) {
    account.value = null
    const response = caught as { statusCode?: number, status?: number }
    const status = response?.statusCode ?? response?.status
    if (status === 401 || status === 403) await navigateTo('/admin/login', { replace: true })
    else error.value = 'Не удалось проверить сессию. Проверьте соединение и повторите попытку.'
  } finally { pending.value = false }
}
onMounted(verify)
async function logout() {
  try {
    await $fetch('/api/auth/logout', { method: 'POST' })
    account.value = null
    await navigateTo('/admin/login', { replace: true })
  } catch { error.value = 'Не удалось завершить сессию. Повторите попытку.' }
}
</script>

<template>
  <div v-if="account && !pending" class="admin-layout">
    <aside class="admin-sidebar">
      <div class="admin-brand"><div class="brand brand-centered"><img v-if="branding.logoUrl" :src="branding.logoUrl" :alt="displayName" class="brand-icon" width="88" height="88"><strong v-else class="brand-name">{{ displayName }}</strong></div><small>{{ account.login }}</small></div>
      <nav class="admin-nav" aria-label="Разделы управления">
        <NuxtLink v-for="link in links" :key="link.to" :to="link.to" :aria-current="route.path === link.to ? 'page' : undefined"><component :is="link.icon" :size="19" aria-hidden="true" /><span>{{ link.label }}</span></NuxtLink>
      </nav>
      <div class="admin-sidebar-actions">
        <NuxtLink to="/" class="admin-external"><ExternalLink :size="17" aria-hidden="true" /> На сайт</NuxtLink>
        <BaseButton variant="secondary" @click="logout"><LogOut :size="17" aria-hidden="true" /> Выйти</BaseButton>
      </div>
    </aside>
    <div class="admin-main"><BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><slot /></div>
  </div>
  <main v-else class="site-shell auth-shell">
    <p v-if="pending" role="status">Проверка сессии…</p>
    <section v-else-if="error" class="editor-panel editor-content">
      <BaseNotice kind="error">{{ error }}</BaseNotice>
      <BaseButton block @click="verify">Повторить проверку</BaseButton>
      <NuxtLink to="/" class="back-link">На главную</NuxtLink>
    </section>
    <p v-else role="status">Переходим ко входу…</p>
  </main>
</template>
