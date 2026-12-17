<script setup lang="ts">
import { UserRound, LayoutDashboard, Palette, Users, History, Layers, LogOut, ExternalLink, Image, Mail, CreditCard, ShoppingBag, BookOpen, Star, ShieldCheck, Activity, MessagesSquare, ChartNoAxesCombined, FileText, MessageSquareHeart, ChevronLeft, Building2, Braces } from '@lucide/vue'
import BaseLoader from '~/components/ui/BaseLoader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AccountView } from '#shared/types/admin'
import { setupAdminPages, type InstallationPublic } from '#shared/types/installation'

const { branding, displayName } = useBranding()
const account = useState<AccountView | null>('admin-account', () => null)
const pending = ref(true)
const setupRequired = useState<boolean>('installation-required', () => false)
const error = ref('')
const route = useRoute()
const mobile = ref(false)
const desktopCollapsed = useState('admin-sidebar-collapsed', () => false)
const mobileExpanded = ref(false)
const collapsed = computed(() => mobile.value ? !mobileExpanded.value : desktopCollapsed.value)
let viewport: MediaQueryList | undefined
function syncViewport() {
  mobile.value = viewport?.matches ?? false
  mobileExpanded.value = false
}
function toggleSidebar() {
  if (mobile.value) mobileExpanded.value = !mobileExpanded.value
  else desktopCollapsed.value = !desktopCollapsed.value
}
function closeMobile() { if (mobile.value) mobileExpanded.value = false }
function onEscape(event: KeyboardEvent) { if (event.key === 'Escape') closeMobile() }
onMounted(() => {
  viewport = window.matchMedia('(max-width: 799px)')
  syncViewport()
  viewport.addEventListener('change', syncViewport)
  window.addEventListener('keydown', onEscape)
})
onBeforeUnmount(() => {
  viewport?.removeEventListener('change', syncViewport)
  window.removeEventListener('keydown', onEscape)
})
watch(() => route.path, closeMobile)
const links = [
  { to: '/admin', label: 'Обзор', icon: LayoutDashboard },
  { to: '/admin/setup', label: 'Настройка сервиса', icon: ShieldCheck },
  { to: '/admin/community', label: 'Отзывы и партнёры', icon: MessageSquareHeart },
  { to: '/admin/branding', label: 'Настройки бренда', icon: Palette },
  { to: '/admin/profile', label: 'Мой профиль', icon: UserRound },
  { to: '/admin/accounts', label: 'Администраторы', icon: ShieldCheck },
  { to: '/admin/creators', label: 'Пользователи', icon: Users },
  { to: '/admin/catalog', label: 'Шаблоны и категории', icon: Layers },
  { to: '/admin/payments', label: 'Платежи', icon: CreditCard },
  { to: '/admin/orders', label: 'Заказы', icon: ShoppingBag },
  { to: '/admin/finance', label: 'Финансовый журнал', icon: BookOpen },
  { to: '/admin/stars', label: 'Telegram Stars', icon: Star },
  { to: '/admin/operations', label: 'Очереди и безопасность', icon: Activity },
  { to: '/admin/invitations', label: 'Открытки', icon: Mail },
  { to: '/admin/media', label: 'Мультимедиа', icon: Image },
  { to: '/admin/support', label: 'Поддержка', icon: MessagesSquare },
  { to: '/admin/metrica', label: 'Яндекс Метрика', icon: ChartNoAxesCombined },
  { to: '/admin/legal', label: 'Юридические документы', icon: FileText },
  { to: '/admin/legal-variables', label: 'Переменные документов', icon: Braces },
  { to: '/admin/executor', label: 'Реквизиты исполнителя', icon: Building2 },
  { to: '/admin/audit', label: 'Журнал изменений', icon: History },
]
const visibleLinks = computed(() => setupRequired.value ? links.filter(link => setupAdminPages.includes(link.to)) : links)
useHead({ meta: [{ name: 'robots', content: 'noindex, nofollow' }] })
async function verify() {
  pending.value = true
  error.value = ''
  try {
    account.value = await $fetch<AccountView>('/api/auth/me')
    if (account.value.must_change_password) {
      account.value = null
      await navigateTo('/admin/login', { replace: true })
      return
    }
    const setup = await $fetch<InstallationPublic>('/internal/installation', { retry: 0 })
    setupRequired.value = setup.required
    if (setup.required && !setupAdminPages.includes(route.path)) await navigateTo('/admin/setup', { replace: true })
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
  <div v-if="account && !pending" class="admin-layout" :data-collapsed="collapsed" :data-mobile="mobile" :style="{ '--admin-nav-count': visibleLinks.length }">
    <aside class="admin-sidebar">
      <div class="admin-sidebar-header">
      <button type="button" class="admin-collapse" :aria-expanded="!collapsed" aria-controls="admin-navigation" :aria-label="collapsed ? 'Развернуть меню' : 'Свернуть меню'" :title="collapsed ? 'Развернуть меню' : 'Свернуть меню'" @click="toggleSidebar"><ChevronLeft :size="17" aria-hidden="true" /></button>
      <div class="admin-brand"><div class="brand brand-centered"><img v-if="branding.logoUrl" :src="branding.logoUrl" :alt="displayName" class="brand-icon" width="88" height="88"><strong v-else class="brand-name">{{ displayName }}</strong></div></div>
      </div>
      <nav id="admin-navigation" class="admin-nav" aria-label="Разделы управления">
        <NuxtLink v-for="link in visibleLinks" :key="link.to" :to="link.to" :aria-label="link.label" :title="link.label" :aria-current="route.path === link.to ? 'page' : undefined"><span class="admin-nav-motion"><component :is="link.icon" :size="19" :stroke-width="1.8" aria-hidden="true" /><span class="admin-nav-label">{{ link.label }}</span></span></NuxtLink>
      </nav>
      <div class="admin-sidebar-actions" role="group" aria-label="Действия">
        <NuxtLink v-if="!setupRequired" to="/" aria-label="На сайт" title="На сайт"><span class="admin-nav-motion"><ExternalLink :size="19" :stroke-width="1.8" aria-hidden="true" /><span class="admin-nav-label">На сайт</span></span></NuxtLink>
        <button type="button" class="admin-logout" aria-label="Выйти" title="Выйти" @click="logout"><span class="admin-nav-motion"><LogOut :size="19" :stroke-width="1.8" aria-hidden="true" /><span class="admin-nav-label">Выйти</span></span></button>
      </div>
    </aside>
    <button v-if="mobile && !collapsed" type="button" class="admin-mobile-dismiss" aria-label="Закрыть меню" @click="closeMobile" />
    <div class="admin-main" :inert="mobile && !collapsed"><BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><slot /></div>
  </div>
  <main v-else class="site-shell auth-shell admin-auth-shell" :class="{ 'admin-session-loading': pending || !error }">
    <BaseLoader v-if="pending" icon-only />
    <section v-else-if="error" class="editor-panel editor-content">
      <BaseNotice kind="error">{{ error }}</BaseNotice>
      <BaseButton block @click="verify">Повторить проверку</BaseButton>
      <NuxtLink v-if="!setupRequired" to="/" class="back-link">На главную</NuxtLink>
    </section>
    <BaseLoader v-else icon-only />
  </main>
</template>

<style scoped>
.admin-session-loading { min-height: 100dvh; place-content: center; }
</style>
