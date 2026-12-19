<script setup lang="ts">
import { Bookmark, CreditCard, Heart, House, LogOut, Menu, Plus, UserRound, MessageCircle } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
defineProps<{ minimal?: boolean }>()
const { branding, displayName } = useBranding()
const route = useRoute()
const router = useRouter()
const session = useCreatorSession()
const { creator, loggingOut } = session
const menuOpen = ref(false)
const logoutError = ref('')
onMounted(() => {
  if (route.path !== '/account' && route.path !== '/constructor') void session.load().catch(() => {})
})
async function logout() {
  logoutError.value = ''
  if (route.path === '/constructor') {
    menuOpen.value = false
    await router.push('/account')
    if (router.currentRoute.value.path !== '/account') return
  }
  try {
    await session.logout()
    menuOpen.value = false
  } catch {
    logoutError.value = 'Не удалось выйти из аккаунта. Попробуйте ещё раз.'
    menuOpen.value = true
  }
}
</script>

<template>
  <header class="site-header" :class="{ 'site-header--minimal': minimal }">
    <div class="site-shell header-inner">
      <BaseButton class="header-menu-toggle" variant="secondary" icon-only aria-label="Меню сайта" title="Меню сайта" aria-haspopup="dialog" :aria-expanded="menuOpen" @click="menuOpen = true"><Menu :size="21" aria-hidden="true" /></BaseButton>
      <NuxtLink to="/" class="brand" aria-label="На главную">
        <img v-if="branding.logoUrl" :src="branding.logoUrl" :alt="displayName" class="brand-icon" width="108" height="108">
        <span v-else class="brand-icon brand-mark"><Heart :size="20" aria-hidden="true" /></span>
      </NuxtLink>
      <NuxtLink to="/account" class="header-action header-account-link" :aria-label="creator?.display_name || 'Личный кабинет'" title="Личный кабинет">
        <UserRound :size="18" aria-hidden="true" />
        <span class="header-account-full">{{ creator?.display_name || 'Личный кабинет' }}</span>
        <span class="header-account-short">{{ creator?.display_name || 'Кабинет' }}</span>
      </NuxtLink>
    </div>
    <BaseDialog v-model="menuOpen" title="Меню сайта" :close-disabled="loggingOut">
      <div v-if="creator" class="site-menu-profile"><UserRound :size="24" aria-hidden="true" /><div><strong>{{ creator.display_name }}</strong><small v-if="creator.username">@{{ creator.username }}</small></div></div>
      <nav class="site-menu-links" aria-label="Навигация по сайту">
        <NuxtLink to="/" @click="menuOpen = false"><House :size="20" aria-hidden="true" />Главная</NuxtLink>
        <NuxtLink to="/constructor" @click="menuOpen = false"><Plus :size="20" aria-hidden="true" />Создать открытку</NuxtLink>
        <NuxtLink to="/account" @click="menuOpen = false"><UserRound :size="20" aria-hidden="true" />{{ creator ? 'Мои открытки' : 'Личный кабинет' }}</NuxtLink>
        <NuxtLink v-if="creator" to="/account?section=purchases" @click="menuOpen = false"><CreditCard :size="20" aria-hidden="true" />История покупок</NuxtLink>
        <NuxtLink v-if="creator" to="/account?section=templates" @click="menuOpen = false"><Bookmark :size="20" aria-hidden="true" />Мои шаблоны</NuxtLink>
        <NuxtLink to="/purchase" @click="menuOpen = false"><CreditCard :size="20" aria-hidden="true" />Тарифы и условия</NuxtLink>
        <NuxtLink to="/support" @click="menuOpen = false"><MessageCircle :size="20" aria-hidden="true" />Поддержка</NuxtLink>
      </nav>
      <BaseNotice v-if="logoutError" kind="error">{{ logoutError }}</BaseNotice>
      <BaseButton v-if="creator" variant="secondary" block :loading="loggingOut" @click="logout"><LogOut :size="18" aria-hidden="true" />Выйти из аккаунта</BaseButton>
    </BaseDialog>
  </header>
</template>

<style scoped>
.site-header .header-inner{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);min-height:96px;gap:12px}
.site-header .brand{grid-column:2;justify-self:center;justify-content:center}
.site-header .brand-icon{width:84px;height:84px;flex:0 0 84px;object-fit:contain}
.header-menu-toggle{grid-column:1;grid-row:1;justify-self:start;align-self:center}
.brand{grid-row:1}
.site-header--minimal{border:0;background:transparent}
.site-header--minimal .header-inner{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);min-height:116px}
.site-header--minimal .brand-icon{width:112px;height:112px;flex-basis:112px}
.header-account-link{grid-column:3;grid-row:1;justify-self:end;align-self:center;max-width:100%;min-width:0;padding:0 clamp(8px,1.4vw,14px);border:1px solid color-mix(in srgb,var(--brand-primary) 26%,var(--line));border-radius:999px;background:color-mix(in srgb,var(--brand-primary) 5%,var(--surface));text-decoration:none;transition:background var(--ui-motion-fast) ease}
.header-account-link:hover{background:color-mix(in srgb,var(--brand-primary) 10%,var(--surface))}
.header-account-link span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.header-account-short{display:none}
.site-menu-profile{display:flex;align-items:center;gap:12px;padding:12px;border-radius:var(--ui-control-radius);background:var(--page);overflow-wrap:anywhere}
.site-menu-profile svg,.site-menu-links svg{flex:none;color:var(--brand-ink)}
.site-menu-profile>div{display:grid;min-width:0;gap:2px}
.site-menu-profile small{color:var(--muted)}
.site-menu-links{display:grid;gap:4px}
.site-menu-links a{display:flex;gap:12px;align-items:center;min-height:var(--ui-target-size);padding:8px 12px;color:var(--ink);font-weight:650;text-decoration:none;border-radius:var(--ui-control-radius)}
.site-menu-links a:hover,.site-menu-links a.router-link-exact-active{background:color-mix(in srgb,var(--brand-primary) 8%,var(--surface))}
@media(max-width:600px){
  .site-header .header-inner{gap:6px}
  .site-header .brand-icon{width:76px;height:76px;flex-basis:76px}
  .site-header--minimal .header-inner{min-height:100px}
  .site-header--minimal .brand-icon{width:96px;height:96px;flex-basis:96px}
}
@media(max-width:560px){
  .header-account-full,.header-account-link :deep(svg){display:none}
  .header-account-short{display:inline}
}
</style>
