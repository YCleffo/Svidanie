<script setup lang="ts">
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import RecipientExperience from '~/components/preview/RecipientExperience.vue'
import MeetingAgreementPanel from '~/components/preview/MeetingAgreementPanel.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import { Clock, LockKeyhole } from '@lucide/vue'
import type { InvitationAccess, PublicInvitation, RecipientReply } from '#shared/types/invitations'
import type { PreviewDraft } from '#shared/utils/invitation-preview'
import type { LocalMedia } from '#shared/utils/media-preview'
import { invitationShare, isShareKind, type ShareKind } from '#shared/utils/invitation-share'
import { siteOrigin } from '#shared/utils/site-seo'

const { displayName } = useBranding()
const route = useRoute()
const token = String(route.params.token ?? '')
const data = ref<PublicInvitation | null>(null)
const loading = ref(true)
const error = ref('')
const retryable = ref(false)
const requestOptions = { retry: 0, timeout: 10000 } as const
let disposed = false
let inFlight = false
let autoCheckedAt = ''
function statusOf(error: unknown): number {
  const value = error as { statusCode?: number, status?: number, response?: { status?: number } } | null
  return value?.statusCode ?? value?.status ?? value?.response?.status ?? 0
}
function showLoadError(caught: unknown) {
  const status = statusOf(caught)
  retryable.value = ![400, 401, 403, 404, 410].includes(status)
  error.value = status === 410 ? 'Срок действия приглашения истёк.'
    : !retryable.value ? 'Открытка недоступна или ссылка отключена.'
    : status === 429 ? 'Слишком много запросов. Попробуйте позже.'
    : 'Не удалось загрузить открытку. Проверьте подключение к интернету и попробуйте снова.'
}
const submitted = ref(false)
const submittedMeeting = ref(false)
const access = ref<InvitationAccess | null>(null)
const pin = ref('')
const unlocking = ref(false)
const unlockError = ref('')
const pinDigits = computed(() => access.value?.pin_digits ?? 6)
const validPin = computed(() => /^[0-9]+$/.test(pin.value) && pin.value.length === pinDigits.value)
const now = ref(0)
let serverClock: { epoch: number, anchor: number } | null = null
function estimatedNow() {
  return serverClock ? serverClock.epoch + performance.now() - serverClock.anchor : Date.now()
}
const remaining = computed(() => Math.max(0, Math.ceil((Date.parse(access.value?.opens_at ?? '') - now.value) / 1000) || 0))
const countdown = computed(() => [Math.floor(remaining.value / 3600), Math.floor(remaining.value / 60) % 60, remaining.value % 60].map(value => String(value).padStart(2, '0')).join(':'))
let clock: ReturnType<typeof setInterval> | undefined
const { data: sharePreview } = await useFetch<{ kind: ShareKind }>('/internal/share-preview/' + encodeURIComponent(token), { key: 'share-preview:' + token, retry: 0, timeout: 5000 })
const shareMeta = computed(() => sharePreview.value && isShareKind(sharePreview.value.kind) ? invitationShare[sharePreview.value.kind] : null)
const shareOrigin = siteOrigin(useRuntimeConfig().public.siteOrigin)
const pageTheme = computed(() => data.value?.content.theme ?? '')
useHead(() => {
  const meta = shareMeta.value
  const image = meta && shareOrigin ? shareOrigin + '/og/' + meta.image + '.png' : null
  return {
    htmlAttrs: pageTheme.value ? { 'data-theme': pageTheme.value } : {},
    title: 'Личное послание',
    meta: [
      { name: 'robots', content: 'noindex, nofollow, noarchive' },
      { name: 'referrer', content: 'no-referrer' },
      ...(meta ? [
        { property: 'og:type', content: 'website' },
        { property: 'og:site_name', content: displayName.value },
        { property: 'og:locale', content: 'ru_RU' },
        { property: 'og:title', content: meta.title },
        { property: 'og:description', content: meta.description },
        { name: 'twitter:card', content: 'summary_large_image' },
        { name: 'twitter:title', content: meta.title },
        { name: 'twitter:description', content: meta.description },
        ...(image ? [
          { property: 'og:image', content: image },
          { property: 'og:image:width', content: '1200' },
          { property: 'og:image:height', content: '630' },
          { property: 'og:image:alt', content: meta.title },
          { name: 'twitter:image', content: image },
        ] : []),
      ] : []),
    ],
  }
})
const api = '/api/public/invitations/' + encodeURIComponent(token)
async function load() {
  if (inFlight || disposed) return
  inFlight = true
  loading.value = true; error.value = ''; retryable.value = false; data.value = null; access.value = null
  try {
    if (!/^[A-Za-z0-9_-]{43}$/.test(token)) {
      error.value = 'Некорректная ссылка на открытку.'
      return
    }
    const result = await $fetch<InvitationAccess>(api + '/access', requestOptions)
    if (disposed) return
    const serverTime = Date.parse(result.server_time ?? '')
    serverClock = Number.isFinite(serverTime) ? { epoch: serverTime, anchor: performance.now() } : null
    now.value = estimatedNow()
    access.value = result
    if (result.state === 'ready') {
      const invitation = await $fetch<PublicInvitation>(api, requestOptions)
      if (!disposed) data.value = invitation
    } else if (result.state !== 'scheduled' && result.state !== 'pin_required') {
      error.value = 'Открытка недоступна или ссылка отключена.'
    }
  } catch (err) { if (!disposed) showLoadError(err) }
  finally { inFlight = false; if (!disposed) loading.value = false }
}
function tick() {
  if (document.hidden || disposed) return
  now.value = estimatedNow()
  if (access.value?.state === 'scheduled' && access.value.opens_at && !remaining.value && !loading.value && !error.value && autoCheckedAt !== access.value.opens_at) {
    autoCheckedAt = access.value.opens_at
    void load()
  }
}
onMounted(() => {
  now.value = estimatedNow()
  void load()
  clock = setInterval(tick, 1000)
  document.addEventListener('visibilitychange', tick)
})
onBeforeUnmount(() => { disposed = true; pin.value = ''; if (clock) clearInterval(clock); document.removeEventListener('visibilitychange', tick) })
async function unlock() {
  if (unlocking.value || !validPin.value) return
  unlocking.value = true; unlockError.value = ''
  try {
    await $fetch(api + '/unlock', { ...requestOptions, method: 'POST', body: { pin: pin.value } })
    pin.value = ''; await load()
  } catch (err) {
    const status = statusOf(err)
    if ([400, 401, 403, 422].includes(status)) {
      unlockError.value = 'Не удалось открыть. Проверьте PIN-код.'
      pin.value = ''
    } else if (status === 429) {
      unlockError.value = 'Слишком много попыток. Попробуйте позже.'
      pin.value = ''
    } else if ([404, 410, 423].includes(status)) {
      pin.value = ''
      await load()
    } else {
      unlockError.value = 'Не удалось проверить PIN-код. Проверьте подключение и повторите попытку.'
    }
  } finally { unlocking.value = false }
}
const draft = computed<PreviewDraft | null>(() => data.value ? { category: data.value.category_id ?? '', templateId: '', version: 0, theme: data.value.content.theme, icon: data.value.icon, title: data.value.title, defaultMessage: data.value.default_message, animation: data.value.animation, background: data.value.content.background, colors: data.value.colors ?? null, recipient: data.value.content.recipient, message: data.value.content.message } : null)
const attachments = computed<LocalMedia[]>(() => (data.value?.attachments ?? []).map(item => ({ id: item.id, url: api + '/media/' + item.id, kind: item.kind, name: 'Медиа' })))
async function opened() {
  await $fetch(api + '/open', { ...requestOptions, method: 'POST' })
}
async function reply(payload: RecipientReply) {
  await $fetch(api + '/reply', { ...requestOptions, method: 'POST', body: payload })
  submitted.value = true
  submittedMeeting.value = payload.decision === 'accepted' && !!data.value?.content.scenario?.meeting?.negotiate
}
</script>
<template>
  <div class="ambient-page recipient-page">
  <DecorativeBackground v-if="draft" :config="draft.background" page />
  <main class="site-shell auth-shell">
    <p v-if="loading" role="status">Загрузка открытки…</p>
    <section v-else-if="error" class="editor-panel recipient-access-panel">
      <BaseNotice kind="error">{{ error }}</BaseNotice>
      <BaseButton v-if="retryable" block @click="load">Повторить попытку</BaseButton>
      <NuxtLink v-else to="/" class="back-link">На главную</NuxtLink>
    </section>
    <section v-else-if="access?.state === 'scheduled'" class="editor-panel recipient-access-panel">
      <div class="recipient-access-icon" aria-hidden="true"><Clock :size="34" /></div>
      <h1>{{ access.hint || 'Ещё не время!' }}</h1><p role="timer" class="opening-countdown">{{ countdown }}</p>
      <p>Открытка станет доступна {{ access.opens_at ? new Date(access.opens_at).toLocaleString('ru-RU') : '' }}.</p>
      <BaseButton @click="load">Проверить доступ</BaseButton>
    </section>
    <form v-else-if="access?.state === 'pin_required'" class="editor-panel recipient-access-panel" @submit.prevent="unlock">
      <div class="recipient-access-icon" aria-hidden="true"><LockKeyhole :size="34" /></div>
      <h1>{{ access.pin_question || 'Открытка защищена' }}</h1>
      <BasePasswordField v-model="pin"  label="PIN-код" class="recipient-pin" inputmode="numeric" autocomplete="off" required :maxlength="pinDigits" :pattern="'[0-9]{' + pinDigits + '}'" placeholder="Введите PIN-код" />
      <BaseNotice v-if="unlockError" kind="error">{{ unlockError }}</BaseNotice>
      <BaseButton type="submit" :loading="unlocking" :disabled="!validPin">Открыть открытку</BaseButton>
    </form>
    <template v-else-if="data && draft">
      <BaseNotice v-if="data.responded" kind="info">Ответ на эту открытку уже сохранён.</BaseNotice>
      <RecipientExperience :draft="draft" :settings="data.content" :media="null" :attachments="attachments" :live="true" :answered="data.responded" :open-request="opened" :reply-request="reply" />
      <p v-if="submitted" role="status">Ответ сохранён.</p>
      <MeetingAgreementPanel v-if="data.meeting_agreement || submittedMeeting" :initial="data.meeting_agreement" :endpoint="api + '/meeting'" side="recipient" />
    </template>
  </main>
  </div>
</template>
