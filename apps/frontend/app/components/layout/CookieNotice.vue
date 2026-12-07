<script setup lang="ts">
const choice = useCookie<'essential' | 'preferences' | null>('loventra_cookie_choice_v1', { default: () => null, maxAge: 180 * 86400, sameSite: 'lax', secure: import.meta.env.PROD && useRequestURL().protocol === 'https:' })
const opened = useState('cookie-settings-open', () => false)
const route = useRoute()
const visible = computed(() => !route.path.startsWith('/admin') && (opened.value || !choice.value))
function choose(value: 'essential' | 'preferences') {
  choice.value = value
  opened.value = false
  if (value === 'essential') {
    try { localStorage.removeItem('loventra-recipient-preference') } catch { /* storage unavailable */ }
  }
}
</script>
<template>
  <aside v-if="visible" class="cookie-notice" aria-label="Настройки cookies">
    <div><strong>Немного о cookies 🍪</strong><p>Необходимые cookies обеспечивают вход и защиту открыток. Можно разрешить сохранение необязательных настроек оформления. Рекламные cookies не используются. <NuxtLink to="/cookies">Подробнее</NuxtLink></p></div>
    <div class="cookie-actions"><button type="button" @click="choose('essential')">Только необходимые</button><button type="button" class="cookie-accept" @click="choose('preferences')">Разрешить настройки</button></div>
  </aside>
</template>
<style scoped>
.cookie-notice { position:fixed; z-index:30; bottom:max(16px, env(safe-area-inset-bottom, 0px)); left:50%; transform:translateX(-50%); width:min(660px,calc(100% - 24px)); max-height:calc(100dvh - max(16px, env(safe-area-inset-top, 0px)) - max(16px, env(safe-area-inset-bottom, 0px))); overflow:auto; overscroll-behavior:contain; background:#fff; color:#30252a; padding:16px 19px; border-radius:22px; box-shadow:0 8px 45px #46253525; font-size:.82rem; display:flex; gap:14px; flex-wrap:wrap; align-items:center; }
.cookie-notice strong { font-size:1rem; }.cookie-notice p{margin-top:4px;line-height:1.45;color:#695e68}.cookie-notice a{text-decoration:underline;color:#8d2953}
.cookie-actions{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;width:100%}.cookie-actions button{flex:1 1 160px;min-width:0;min-height:44px;padding:10px 15px;background:#f4edf0;border-radius:999px;font-weight:650}.cookie-actions .cookie-accept{background:#a8295e;color:white}
@media(max-width:480px){.cookie-notice{bottom:max(8px, env(safe-area-inset-bottom, 0px));padding:12px 14px;max-height:calc(100dvh - max(8px, env(safe-area-inset-top, 0px)) - max(8px, env(safe-area-inset-bottom, 0px)))}.cookie-actions{justify-content:stretch}.cookie-actions button{flex:1;padding:9px 8px;font-size:.76rem}}
</style>
