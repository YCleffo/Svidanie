<script setup lang="ts">
import { ArrowDown, ArrowLeft, ArrowRight, Check, Eye, Trash2, X } from '@lucide/vue'
import RecipientSwitch from '~/components/preview/RecipientSwitch.vue'
import { occasionKind, preferredTheme, occasionForAudience, categoryVisible } from '#shared/utils/occasion-palette'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import type { Invitation, InvitationMedia } from '#shared/types/invitations'
import { validateMedia, persistMediaLayout, mediaKey, type LocalMedia, type MediaKind, type MediaLayout } from '#shared/utils/media-preview'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import PersonalPresets from '~/components/preview/PersonalPresets.vue'
import type { VisualPreset } from '#shared/types/visual-presets'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import OccasionMascot from '~/components/preview/OccasionMascot.vue'
import { defaultPolicy, type Background } from '#shared/types/background'
import type { Theme } from '#shared/types/catalog'
import MessageMedia from '~/components/preview/MessageMedia.vue'
import MediaLayoutEditor from '~/components/preview/MediaLayoutEditor.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import OpeningEditor from '~/components/preview/OpeningEditor.vue'
import AttachmentPicker from '~/components/preview/AttachmentPicker.vue'
import { utcDateTime } from '#shared/utils/invitation-access'
import GiftPlanEditor from '~/components/preview/GiftPlanEditor.vue'
import MeetingPlanEditor from '~/components/preview/MeetingPlanEditor.vue'
import ExtraPagesEditor from '~/components/preview/ExtraPagesEditor.vue'
import ExtraPagesSummary from '~/components/preview/ExtraPagesSummary.vue'
import { defaultOpening, emptyCustomization, normalizeCustomization, openingError, defaultMeetingPlan, defaultMeetingOptions, giftKinds, meetingPlanError, keepPagePhotos, messageAttachments, type GiftPlan, type OpeningEffect, type OpeningMode } from '#shared/utils/recipient-flow'
import RecipientExperience from '~/components/preview/RecipientExperience.vue'
import PhoneMockup from '~/components/preview/PhoneMockup.vue'
import PriceAmount from '~/components/ui/PriceAmount.vue'
import CheckoutSummary from '~/components/payment/CheckoutSummary.vue'
import { animationLabels, cardColorVars, themeAllowed, themeLabels, themeOptions, vividTheme } from '#shared/types/catalog'
import { starsPaymentConfig, type StarsConfig, type PaymentConfig, type PaymentOrder, type PublicationTier } from '#shared/types/payments'
import type { TelegramLoginOutcome } from '~/composables/useTelegramLogin'
import { formFingerprint } from '#shared/utils/form-state'
import { DraftHistory } from '#shared/utils/draft-history'
import { deviceDraftKey, freshDraft, freshGuestClaim, guestClaimDraftKey, pruneDeviceDrafts, tabDraftKey as draftKey } from '#shared/utils/draft-storage'
import { problemText } from '#shared/utils/errors'
import { paymentContactProblem } from '#shared/utils/payment-contact'
import { hasPaymentVisit, markPaymentVisit } from '#shared/utils/payment-visit'
import PaymentContactField from '~/components/payment/PaymentContactField.vue'
definePageMeta({ themedFooter: true })

const { categories, templates, draft, scenario, matching, selected, selectCategory, selectTemplate, error: catalogError } = await useCatalog()
const { branding } = useBranding()
const motionPaused = useState('ambient-disabled', () => false)
const route = useRoute()
const creatorSession = useCreatorSession()
const requestedAudience = route.query.recipient
const audience = ref<'her' | 'him'>(requestedAudience === 'him' || (requestedAudience !== 'her' && route.query.category === 'february-23') ? 'him' : 'her')
const mood = computed(() => occasionKind(draft.category, draft.icon))
useHead(() => ({ htmlAttrs: { 'data-theme': draft.theme, 'data-constructor-palette': '' } }))
const visibleCategories = computed(() => categories.value.filter(item => categoryVisible(item.id, audience.value)))
const themeChoices = computed(() => themeOptions(selected.value?.content.themes ?? []))
function applyAudience() {
  const category = occasionForAudience(draft.category, audience.value)
  if (category !== draft.category) selectCategory(category)

  const theme = preferredTheme(mood.value, audience.value, selected.value?.content.themes ?? [])
  if (theme) draft.theme = vividTheme(theme)
}
if (typeof route.query.category === 'string') selectCategory(route.query.category)
const requestedTemplate = route.query.template
if (typeof requestedTemplate === 'string') selectTemplate(requestedTemplate)
const hasRequestedTemplate = typeof requestedTemplate === 'string' && selected.value?.id === requestedTemplate
const hasRequestedAudience = requestedAudience === 'her' || requestedAudience === 'him'
if (!hasRequestedTemplate || hasRequestedAudience || occasionForAudience(draft.category, audience.value) !== draft.category) applyAudience()
watch(audience, applyAudience)
// Category changes select a recipient-appropriate default; explicit template selection preserves its authored theme.
watch(() => draft.category, applyAudience)
const backgroundView = ref<'effects' | 'palette'>('effects')
watch(() => draft.templateId, () => { backgroundView.value = 'effects' })
const hydrated = ref(false)
const previewDialog = useTemplateRef<HTMLDialogElement>('previewDialog')
const previewBody = useTemplateRef<HTMLElement>('previewBody')
const previewPanel = useTemplateRef<HTMLElement>('previewPanel')
const stageBar = useTemplateRef<HTMLElement>('stageBar')
const headerCompact = ref(false)
const HEADER_COMPACT_SCROLL = 6
let lastHeaderScroll = 0
let headerScrollFrame = 0
const syncHeaderCompact = () => {
  headerScrollFrame = 0
  const y = Math.max(0, window.scrollY)
  if (y > HEADER_COMPACT_SCROLL) headerCompact.value = true
  else if (y === 0 && lastHeaderScroll > 0) headerCompact.value = false
  lastHeaderScroll = y
}
const onHeaderScroll = () => {
  if (!headerScrollFrame) headerScrollFrame = requestAnimationFrame(syncHeaderCompact)
}
watch(stageBar, (bar, _, onCleanup) => {
  const shell = bar?.parentElement
  if (!bar || !shell) return
  const measureBar = () => shell.style.setProperty('--constructor-progress-height', bar.getBoundingClientRect().height + 'px')
  measureBar()
  const observer = new ResizeObserver(measureBar)
  observer.observe(bar)
  onCleanup(() => observer.disconnect())
}, { flush: 'post' })
const publicationPanel = useTemplateRef<HTMLElement>('publicationPanel')
const editorOffer = useTemplateRef<HTMLElement>('editorOffer')
const previewOffer = useTemplateRef<HTMLElement>('previewOffer')
let focusPublicationAfterClose = false
const {
  mobile,
  previewOpen,
  previewAvailable,
  dragOffset,
  dragging,
  hasDragged,
  previewClosing,
  backdropOpacity,
  startPreviewDrag,
  movePreviewDrag,
  endPreviewDrag,
  openPreview,
  closePreview,
  previewClosed,
  previewTransitionEnd,
} = useConstructorPreview(previewDialog, previewPanel)
const previewMode = ref<'scenario' | 'card'>('card')
const previewScratch = ref(false)
const autoScenario = ref(false)
const previewModes = [{ value: 'scenario' as const, label: 'Сценарий' }, { value: 'card' as const, label: 'Открытка' }]
const experience = useTemplateRef<InstanceType<typeof RecipientExperience>>('experience')
let effectPreviewRequest = 0
async function previewOpeningEffect(effect: OpeningEffect) {
  const request = ++effectPreviewRequest
  autoScenario.value = previewMode.value === 'card'
  previewMode.value = 'scenario'
  await nextTick()
  if (mobile.value) await openPreview()
  await nextTick()
  if (request === effectPreviewRequest) experience.value?.previewOpeningEffect(effect)
}
async function previewOpeningMode(mode: OpeningMode) {
  autoScenario.value = previewMode.value === 'card'
  previewMode.value = 'scenario'
  await nextTick()
  if (mobile.value && ['scratch', 'envelope', 'none'].includes(mode)) await openPreview()
  await nextTick()
  experience.value?.reset()
}
const custom = ref({ ...emptyCustomization(), meeting: defaultMeetingPlan(), options: defaultMeetingOptions(), media_layout: {} as MediaLayout } as ReturnType<typeof emptyCustomization>)
const giftKind = computed(() => scenario.value.mode === 'greeting' ? giftKinds.get(draft.category) : undefined)
const gift = ref<GiftPlan | null>(null)
watch(giftKind, kind => { gift.value = kind ? { kind, surprise: '', handover: '' } : null }, { immediate: true })
const customSettings = computed(() => ({
  ...scenario.value,
  scenario: { ...custom.value, options: scenario.value.mode === 'invitation' ? custom.value.options : {}, meeting: scenario.value.mode === 'invitation' ? custom.value.meeting : null, gift: gift.value },
}))
const telegram = useTelegram()
const login = useTelegramLogin()
const signInLink = login.link
const signInWaiting = login.waiting
const signInStarting = login.starting
const signInOpen = ref(false)
const signInEnabled = ref(false)
const signInStatusLoading = ref(false)
const signInBusy = ref(false)
const signInError = ref('')
const signedInNow = ref(false)
const authenticated = ref(false)
const assets = ref<InvitationMedia[]>([])
const assetIds = ref<string[]>([])
const pending = shallowRef<{ id: string, file: File, kind: MediaKind, preview: LocalMedia | null }[]>([])
const mediaError = ref('')
const previews = computed<LocalMedia[]>(() => [
  ...assetIds.value.flatMap(id => {
    const asset = assets.value.find(item => item.id === id)
    return asset ? [{ id, url: '/api/media/' + id + '/content', kind: asset.kind, name: id.slice(0, 8) }] : []
  }),
  ...pending.value.flatMap(item => item.preview ? [item.preview] : []),
])
const mediaLayout = computed<MediaLayout>({ get: () => custom.value.media_layout ?? {}, set: value => { custom.value.media_layout = value } })
const visiblePreviews = computed(() => branding.value.mediaEnabled ? previews.value : [])
const mainPreviews = computed(() => messageAttachments(visiblePreviews.value, custom.value))
const photoChoices = computed(() => [
  ...assetIds.value.filter(id => assets.value.some(asset => asset.id === id && asset.kind === 'image')).map(id => ({ id, label: 'Фото · ' + id.slice(0, 8) })),
  ...pending.value.filter(item => item.kind === 'image').map(item => ({ id: item.id, label: item.file.name })),
])
function defaultPlacement(key: string, kind: MediaKind) {
  const next = Object.fromEntries(Object.entries(mediaLayout.value).filter(([id]) => id !== key))
  next[key] = kind === 'image' && !previews.value.some(item => mediaKey(item) !== key && next[mediaKey(item)] === 'background') ? 'background' : 'below'
  mediaLayout.value = next
}
function removeMediaReferences(id: string) {
  mediaLayout.value = Object.fromEntries(Object.entries(mediaLayout.value).filter(([key]) => key !== id))
  for (const page of custom.value.pages ?? []) if (page.photo_id === id) delete page.photo_id
  custom.value.photos = Object.fromEntries(Object.entries(custom.value.photos).filter(([, value]) => value !== id))
}
function setAttachedMedia(ids: string[]) {
  for (const id of assetIds.value) if (!ids.includes(id)) removeMediaReferences(id)
  for (const id of ids) {
    if (!assetIds.value.includes(id) && assets.value.some(asset => asset.id === id && asset.kind === 'audio')) defaultPlacement(id, 'audio')
  }
  assetIds.value = ids
}
function removePending(index: number) {
  const item = pending.value[index]
  if (!item) return
  if (item.preview) URL.revokeObjectURL(item.preview.url)
  removeMediaReferences(item.id)
  pending.value = pending.value.filter((_, position) => position !== index)
}
onBeforeUnmount(() => { for (const item of pending.value) if (item.preview) URL.revokeObjectURL(item.preview.url) })
const saving = ref(false)
const creationKey = ref('')
const checkingCreation = ref(false)
function requestStatus(caught: unknown) {
  const err = caught as { statusCode?: number, status?: number, response?: { status?: number } } | null
  return err?.statusCode ?? err?.status ?? err?.response?.status ?? 0
}
async function recoverCreation() {
  if (!creationKey.value || checkingCreation.value || saved.value) return
  checkingCreation.value = true
  saveError.value = ''
  try {
    saved.value = await $fetch<Invitation>('/api/invitations/creation/' + creationKey.value, { timeout: 10000, retry: 0 })
    step.value = steps.length - 1
    draftNotice.value = ''
    pin.value = ''
    forgetDraft()
  } catch (caught) {
    const status = requestStatus(caught)
    saveError.value = status === 404 ? 'Открытка пока не найдена. Повторите сохранение: повторный запрос не создаст дубликат.'
      : status === 401 ? 'Сессия истекла. Войдите в личный кабинет и вернитесь к черновику.'
      : 'Не удалось проверить сохранение. Попробуйте ещё раз.'
  } finally { checkingCreation.value = false }
}
const saveError = ref('')
const saved = ref<Invitation | null>(null)
const opensAt = ref('')
const pin = ref('')
const opening = ref(defaultOpening())
function applyPreset(value: VisualPreset) {
  const policy = selected.value?.content.background
  if (value.template_id !== draft.templateId || saving.value || saved.value || creationKey.value || !policy || !themeAllowed(selected.value?.content.themes ?? [], value.theme) || !policy.effects.includes(value.background.effect) || value.background.density > policy.max_density || value.background.speed > policy.max_speed || value.background.opacity > policy.max_opacity) return false
  draft.theme = value.theme
  draft.background = { ...value.background }
  opening.value = { ...opening.value, effect: value.opening_effect }
  backgroundView.value = 'effects'
  return true
}
const openingIssue = computed(() => openingError(opening.value, opensAt.value, pin.value) || (scenario.value.mode === 'invitation' ? meetingPlanError(custom.value.meeting) : ''))
watch(opening, value => { custom.value.opening = { ...value } }, { deep: true, immediate: true })

onMounted(async () => {
  let scope: string | null = null
  let mediaLoaded = false
  try {
    if (telegram.active.value && telegram.status.value !== 'authenticated') {
      creatorSession.invalidate()
      return
    }
    const creator = await creatorSession.load(5000)
    authenticated.value = true
    scope = typeof creator.id === 'string' && creator.id ? 'creator:' + creator.id : null
    try {
      assets.value = await $fetch<InvitationMedia[]>('/api/media', { timeout: 5000, retry: 0 })
      mediaLoaded = true
    } catch { /* keep library state */ }
  } catch (caught) {
    if ((caught as { statusCode?: number }).statusCode === 401) scope = 'guest'
  } finally {
    if (!disposed) {
      await initializeDraft(scope, mediaLoaded)
      if (authenticated.value && !draftStored.value && typeof route.query.preset === 'string') {
        try {
          const presets = await $fetch<VisualPreset[]>('/api/identity/presets', { retry: 0, timeout: 5000 })
          const preset = presets.find(item => item.id === route.query.preset)
          if (!preset || !applyPreset(preset)) draftNotice.value = 'Шаблон недоступен. Выберите оформление заново.'
        } catch { draftNotice.value = 'Не удалось загрузить сохранённое оформление.' }
      }
      hydrated.value = true
      if (draftStored.value && deviceWritable && !deviceStored.value) saveRecovery()
      if (creationKey.value && authenticated.value) void recoverCreation()
      await resumeTelegramReturn()
    }
  }
})
function pick(file: File, kind: MediaKind) {
  if (saving.value || saved.value) return
  mediaError.value = ''
  if (assetIds.value.length + pending.value.length >= 5) { mediaError.value = 'Можно прикрепить не больше 5 файлов.'; return }
  const issue = validateMedia(file, kind)
  const heic = authenticated.value && kind === 'image' && /\.(heic|heif)$/i.test(file.name) && file.size > 0 && file.size <= 10 * 1024 * 1024
  if (issue && !heic) { mediaError.value = 'Формат или размер файла не поддерживается.'; return }
  const id = 'pending-' + crypto.randomUUID()
  defaultPlacement(id, kind)
  pending.value = [...pending.value, { id, file, kind, preview: heic ? null : { id, url: URL.createObjectURL(file), kind, name: file.name } }]
}
async function saveInvitation() {
  if (!authenticated.value || saving.value || checkingCreation.value || saved.value || lostMedia.value) return
  if (openingIssue.value) { saveError.value = openingIssue.value; return }
  saving.value = true; saveError.value = ''
  try {
    while (pending.value.length && branding.value.mediaEnabled) {
      const item = pending.value[0]!
      const asset = await $fetch<InvitationMedia>('/api/media/' + item.kind, { method: 'POST', retry: 0, timeout: 60000, body: item.file, headers: { 'Content-Type': 'application/octet-stream', 'Idempotency-Key': item.id.slice('pending-'.length) } })
      assets.value = [asset, ...assets.value]
      assetIds.value = [...assetIds.value, asset.id]
      const next = { ...mediaLayout.value }
      if (next[item.id]) next[asset.id] = next[item.id]!
      mediaLayout.value = next
      for (const page of custom.value.pages ?? []) if (page.photo_id === item.id) page.photo_id = asset.id
      removePending(0)
    }
    if (!creationKey.value) creationKey.value = crypto.randomUUID()
    saveRecovery()
    const ids = branding.value.mediaEnabled ? assetIds.value : []
    const images = photoChoices.value.map(photo => photo.id).filter(id => ids.includes(id))
    const media_layout = persistMediaLayout(mediaLayout.value, mainPreviews.value.map(mediaKey).filter(id => ids.includes(id)))
    saved.value = await $fetch<Invitation>('/api/invitations', { method: 'POST', retry: 0, timeout: 15000, headers: { 'Idempotency-Key': creationKey.value }, body: { template_id: draft.templateId, template_version: draft.version, content: { recipient: draft.recipient, message: draft.message, theme: draft.theme, background: draft.background, scenario: normalizeCustomization({ ...customSettings.value.scenario, media_layout }, images) }, media_ids: ids, opens_at: opening.value.mode === 'scheduled' && opening.value.timing === 'absolute' ? utcDateTime(opensAt.value) : null, ...(opening.value.mode === 'pin' ? { opening_pin: pin.value } : {}) } })
    pin.value = ''
    forgetDraft()
  } catch (caught) {
    const status = requestStatus(caught)
    if (status === 401) saveError.value = 'Сессия истекла. Войдите в личный кабинет и вернитесь к черновику.'
    else if (status === 413) saveError.value = 'Файл слишком большой. Замените его и повторите сохранение.'
    else if (status === 422) saveError.value = 'Проверьте настройки и файлы открытки. Черновик сохранён.'
    else if (status === 409) saveError.value = 'Не удалось сохранить открытку: шаблон, вложения или лимит изменились. Проверьте данные.'
    else if (creationKey.value) saveError.value = 'Сервер не подтвердил сохранение. Проверьте результат перед повторной попыткой.'
    else saveError.value = 'Не удалось загрузить вложение. Уже загруженные файлы сохранены; повторите попытку.'
  }
  finally { saving.value = false }
}
const steps = ['Оформление', 'Послание', 'Предпросмотр'] as const
const step = ref(0)
const atPreviewStep = computed(() => step.value === steps.length - 1)
const offerInPreview = computed(() => atPreviewStep.value && hydrated.value && !saved.value && mobile.value && previewOpen.value)
const offerTarget = computed(() => offerInPreview.value ? previewOffer.value : editorOffer.value)
const stageProgress = computed(() => (100 * step.value / (steps.length - 1)) + '%')
const previewGuide = ref<'ready' | 'shown' | 'done'>('ready')
// Bump only the hint revision to show it again without resetting saved drafts.
const previewGuideRevision = 2
const previewGuideDuration = 6000
const previewOutlineTransition = 160
const mobilePreviewAction = useTemplateRef<HTMLElement>('mobilePreviewAction')
const previewOrbit = useTemplateRef<SVGGElement>('previewOrbit')
const previewPulseActive = ref(false)
const previewOutlineActive = ref(false)
let previewGuideTimer: ReturnType<typeof setTimeout> | undefined
let previewReduceMotion: MediaQueryList | undefined
let previewHop: Animation | undefined
let previewSweep: Animation | undefined
function previewButton() { return mobilePreviewAction.value?.querySelector<HTMLButtonElement>('.mobile-preview-button') }
function focusPreviewButton() {
  previewButton()?.focus({ preventScroll: true })
}
function dismissPreviewGuide() {
  if (previewGuideTimer !== undefined) clearTimeout(previewGuideTimer)
  previewGuideTimer = undefined
  if (import.meta.client && mobilePreviewAction.value?.querySelector('.preview-guide-arrow') === document.activeElement) focusPreviewButton()
  previewGuide.value = 'done'
}
function openPreviewFromGuide() {
  focusPreviewButton()
  void openPreview()
}
function stopPreviewPulse() {
  previewHop?.cancel()
  previewSweep?.cancel()
  previewHop = previewSweep = undefined
  previewPulseActive.value = false
}
function pulsePreviewButton() {
  if (!mobile.value || previewOpen.value || step.value === steps.length - 1) return
  const wasOutlined = previewOutlineActive.value
  previewOutlineActive.value = true
  if (motionPaused.value || previewReduceMotion?.matches) return
  const button = previewButton()
  const orbit = previewOrbit.value
  if (!button?.animate || !orbit?.animate) return
  const delay = previewSweep
    ? Math.max(0, (previewSweep.effect?.getTiming().delay ?? 0) - Number(previewSweep.currentTime ?? 0))
    : wasOutlined ? previewOutlineTransition : 0
  // Continue from the visible position so rapid edits don't keep resetting the sweep to its start.
  const from = previewHop ? getComputedStyle(button).transform : 'none'
  const orbitStyle = getComputedStyle(orbit)
  const phase = (Number.parseFloat(orbitStyle.strokeDashoffset) || 0) % 100
  const opacity = Math.max(.55, Number(orbitStyle.opacity))
  previewHop?.cancel()
  previewSweep?.cancel()
  previewHop = button.animate([
    { transform: from, easing: 'cubic-bezier(.15,.55,.3,1)' },
    { transform: 'translateY(-5px)', offset: .28, easing: 'ease-in' },
    { transform: 'none', offset: .55, easing: 'ease-out' },
    { transform: 'translateY(-2px)', offset: .72, easing: 'ease-in-out' },
    { transform: 'none' },
  ], { duration: 640, delay })
  const sweep = orbit.animate([
    { strokeDashoffset: `${phase}px`, opacity },
    { strokeDashoffset: `${phase - 30}px`, opacity: 1, offset: .15 },
    { strokeDashoffset: `${phase - 164}px`, opacity: 1, offset: .82 },
    { strokeDashoffset: `${phase - 200}px`, opacity: 0 },
  ], { duration: 1650, delay })
  previewSweep = sweep
  previewPulseActive.value = true
  sweep.onfinish = () => { if (previewSweep === sweep) stopPreviewPulse() }
}
function onPreviewMotionPreference() {
  if (previewReduceMotion?.matches) stopPreviewPulse()
}
watch(previewOpen, opened => {
  if (opened) dismissPreviewGuide()
  else if (mobile.value) {
    autoScenario.value = false
    previewMode.value = 'card'
  }
})
watch([mobile, previewOpen, step, motionPaused], ([smallScreen, opened, current, paused]) => {
  if (!smallScreen || opened || current === steps.length - 1 || paused) stopPreviewPulse()
})
let stepHistoryGuard = false
const constructorHistory = useRouter().options.history
let stageScrollFrame = 0
function resetStageScroll() {
  if (headerScrollFrame) cancelAnimationFrame(headerScrollFrame)
  headerScrollFrame = 0
  lastHeaderScroll = 0
  window.scrollTo({ top: 0, behavior: 'instant' })
}
watch(step, value => {
  if (!import.meta.client || !hydrated.value) return
  resetStageScroll()
  // The new stage may change the document height and the focused button after
  // Vue renders. Keep the same compact header and settle at the start of the stage.
  if (stageScrollFrame) cancelAnimationFrame(stageScrollFrame)
  stageScrollFrame = requestAnimationFrame(() => {
    stageScrollFrame = 0
    resetStageScroll()
  })
  if (stepHistoryGuard) {
    stepHistoryGuard = false
    return
  }
  if (constructorHistory.state.constructorStep !== value) constructorHistory.push(constructorHistory.location, { constructorStep: value })
}, { flush: 'post' })
function onConstructorPop(event: PopStateEvent) {
  const value = (event.state as { constructorStep?: number } | null)?.constructorStep
  if (typeof value === 'number' && value >= 0 && value < steps.length && value !== step.value) {
    stepHistoryGuard = true
    if (previewOpen.value && value !== steps.length - 1) closePreview()
    step.value = value
  }
}
watch(hydrated, ready => {
  if (ready && import.meta.client) constructorHistory.replace(constructorHistory.location, { constructorStep: step.value })
}, { flush: 'post' })
onMounted(() => {
  if (!import.meta.client) return
  window.addEventListener('popstate', onConstructorPop)
})
onBeforeUnmount(() => {
  if (!import.meta.client) return
  window.removeEventListener('popstate', onConstructorPop)
})
watch(previewMode, value => {
  if (value === 'card') autoScenario.value = false
  if (previewBody.value) previewBody.value.scrollTop = 0
}, { flush: 'post' })
watch(() => JSON.stringify([
  draft.recipient, draft.message, draft.theme, draft.category, draft.templateId, draft.version, draft.background,
  custom.value.titles, custom.value.buttons, custom.value.options, custom.value.pages, custom.value.photos, custom.value.media_layout,
  gift.value, assetIds.value,
]), () => {
  if (previewMode.value === 'scenario' && autoScenario.value) {
    autoScenario.value = false
    previewMode.value = 'card'
  }
})
const { data: payment, execute: loadPayment, status: paymentStatus } = useAsyncData<PaymentConfig>('constructor-payment', async () => {
  const base = await $fetch<PaymentConfig>('/api/payments/config')
  return telegram.active.value && base.mode !== 'mock' ? starsPaymentConfig(await $fetch<StarsConfig>('/api/payments/stars/config')) : base
}, { server: false, immediate: false })
watch(() => hydrated.value && atPreviewStep.value && (!saved.value || saved.value.status === 'draft'), value => { if (value) void loadPayment() }, { immediate: true })
watch(saved, value => { if (value && !payment.value) void loadPayment() })
const origin = ref('')
const paymentRequest = { retry: 0, timeout: 15000 } as const
const webapp = () => (window as Window & { Telegram?: { WebApp?: TelegramWebApp } }).Telegram?.WebApp
const paying = ref(false)
const payError = ref('')
const payContact = ref('')
const payContactError = ref('')
const paymentNotice = ref('')
const pendingOrder = ref<PaymentOrder | null>(null)
const activeOrder = computed(() => pendingOrder.value && ['creating', 'pending', 'review'].includes(pendingOrder.value.status) ? pendingOrder.value : null)
const hasPendingLink = computed(() => {
  const order = pendingOrder.value
  return !!order && order.status !== 'succeeded' && order.mode !== 'mock' && !!order.confirmation_url
})
const invoiceOpen = ref(false)
const publicationTier = ref<PublicationTier>('standard')
const displayedPublicationTier = computed(() => activeOrder.value?.publication_tier ?? publicationTier.value)
let invoiceGeneration = 0
let invoiceTimer: ReturnType<typeof setTimeout> | undefined
const publicationOptions = computed<{ value: PublicationTier, label: string }[]>(() => {
  const options: { value: PublicationTier, label: string }[] = []
  if (payment.value?.available) options.push({ value: 'standard', label: 'Стандарт' })
  if (payment.value?.premium_available && payment.value.premium) options.push({ value: 'premium', label: 'Premium' })
  return options
})
const publicationPrice = computed(() => publicationTier.value === 'premium' ? payment.value?.premium ?? null : payment.value?.tariff ?? null)
const selectedPublicationAvailable = computed(() => publicationTier.value === 'premium' ? !!(payment.value?.premium_available && payment.value.premium) : !!payment.value?.available)
const publicationAvailable = computed(() => !!(payment.value?.available || (payment.value?.premium_available && payment.value.premium)))
const telegramPaymentBlocked = computed(() => telegram.active.value && (telegram.status.value !== 'authenticated' || (payment.value?.mode !== 'mock' && (payment.value?.mode !== 'telegram_stars' || !webapp()?.openInvoice))))
const savedPublished = computed(() => saved.value?.status === 'published' && !!saved.value.token)
const invitationLink = computed(() => saved.value?.token ? origin.value + '/invite/' + saved.value.token : '')
const activeMockOrder = computed(() => payment.value?.mode === 'mock' && pendingOrder.value?.mode === 'mock' && pendingOrder.value.status === 'pending' ? pendingOrder.value : null)
watch(payment, config => {
  if (!config) return
  if (publicationOptions.value.length && !publicationOptions.value.some(option => option.value === publicationTier.value)) {
    publicationTier.value = publicationOptions.value[0]!.value
  }
}, { immediate: true })
function selectPublicationTier(value: PublicationTier) {
  if (paying.value || invoiceOpen.value || activeOrder.value) return
  publicationTier.value = value
  payError.value = ''
  paymentNotice.value = ''
}
function clearInvoiceTimer() {
  if (invoiceTimer) clearTimeout(invoiceTimer)
  invoiceTimer = undefined
}
async function refreshSavedInvitation() {
  if (!saved.value) return
  try {
    const rows = await $fetch<Invitation[]>('/api/invitations', paymentRequest)
    const current = rows.find(row => row.id === saved.value?.id)
    if (current) saved.value = current
  } catch { /* keep last confirmed state */ }
}
async function copyInvitationLink() {
  if (!invitationLink.value) return
  try {
    await navigator.clipboard.writeText(invitationLink.value)
    paymentNotice.value = 'Ссылка скопирована.'
  } catch {
    payError.value = 'Не удалось скопировать. Выберите ссылку вручную.'
  }
}
function openStarsInvoice(order: PaymentOrder) {
  const sdk = webapp()
  if (!telegram.active.value || !sdk?.openInvoice || !order.confirmation_url) {
    payError.value = 'Откройте Lovrenta в актуальной версии Telegram.'
    return
  }
  if (!['creating', 'pending', 'review'].includes(order.status)) return
  const generation = ++invoiceGeneration
  invoiceOpen.value = true
  payError.value = ''
  paymentNotice.value = ''
  clearInvoiceTimer()
  invoiceTimer = setTimeout(() => {
    if (disposed || generation !== invoiceGeneration) return
    invoiceOpen.value = false
    invoiceGeneration++
    paymentNotice.value = 'Telegram не вернул статус счёта. Нажмите «Проверить оплату».'
  }, 90000)
  try {
    sdk.openInvoice(order.confirmation_url, status => {
      if (disposed || generation !== invoiceGeneration) return
      invoiceGeneration++
      clearInvoiceTimer()
      invoiceOpen.value = false
      paymentNotice.value = status === 'cancelled' ? 'Окно оплаты закрыто. Заказ сохранён — можно проверить оплату.'
        : status === 'failed' ? 'Telegram не подтвердил оплату. Проверьте статус заказа.'
        : 'Ожидаем подтверждение оплаты от сервера.'
      void refreshPayment(order)
    })
  } catch {
    invoiceGeneration++
    clearInvoiceTimer()
    invoiceOpen.value = false
    payError.value = 'Не удалось открыть счёт Telegram. Проверьте статус заказа.'
  }
}
async function refreshPayment(order: PaymentOrder) {
  if (!['creating', 'pending', 'review'].includes(order.status)) return
  paying.value = true
  payError.value = ''
  try {
    const updated = await $fetch<PaymentOrder>('/api/payments/orders/' + order.id + '/refresh', { ...paymentRequest, method: 'POST' })
    pendingOrder.value = updated
    await refreshSavedInvitation()
    if (updated.status === 'succeeded') paymentNotice.value = ''
    else paymentNotice.value = 'Статус оплаты проверен. Ожидаем подтверждение.'
  } catch {
    payError.value = 'Не удалось проверить статус оплаты. Повторите проверку позже.'
  } finally {
    paying.value = false
  }
}
async function simulatePublicationPayment(outcome: 'succeeded' | 'canceled') {
  const order = pendingOrder.value
  if (!order || paying.value) return
  paying.value = true
  payError.value = ''
  paymentNotice.value = ''
  try {
    await $fetch('/api/payments/orders/' + order.id + '/mock', { ...paymentRequest, method: 'POST', body: { outcome } })
    if (outcome === 'canceled') {
      pendingOrder.value = null
      paymentNotice.value = 'Тестовый платёж отменён.'
    } else {
      await refreshSavedInvitation()
      if (saved.value?.status !== 'published') paymentNotice.value = 'Оплата подтверждена. Обновляем открытку…'
    }
  } catch {
    payError.value = 'Не удалось выполнить тестовый платёж. Повторите попытку.'
  } finally {
    paying.value = false
  }
}
async function payPublication() {
  const config = payment.value
  const row = saved.value
  const price = publicationPrice.value
  if (!config || !row || !price || paying.value || invoiceOpen.value || telegramPaymentBlocked.value || !selectedPublicationAvailable.value || config.mode === 'disabled') return
  payContactError.value = ''
  if (config.mode === 'yookassa_live') {
    const problem = paymentContactProblem(payContact.value)
    payContactError.value = problem
    if (problem) return
  }
  paying.value = true
  payError.value = ''
  paymentNotice.value = ''
  try {
    const order = await $fetch<PaymentOrder>('/api/payments/checkout', {
      ...paymentRequest,
      method: 'POST',
      body: {
        invitation_id: row.id,
        revision: row.revision,
        tariff_revision: price.revision,
        publication_tier: publicationTier.value,
        currency: config.mode === 'telegram_stars' ? 'XTR' : 'RUB',
        product: 'publication',
        customer_contact: payContact.value.trim() || null,
      },
    })
    pendingOrder.value = order
    if (order.status === 'succeeded') {
      await refreshSavedInvitation()
      return
    }
    if (order.mode === 'telegram_stars' && telegram.active.value) {
      openStarsInvoice(order)
      return
    }
    if (order.mode === 'mock') {
      if (order.status !== 'pending') await refreshSavedInvitation()
      return
    }
    if (order.confirmation_url) {
      window.location.assign(order.confirmation_url)
      return
    }
    paymentNotice.value = 'Заказ создан. Проверьте статус оплаты.'
  } catch (caught) {
    const detail = problemText((caught as { data?: { detail?: unknown } }).data?.detail)
    payError.value = detail
      ? 'Не удалось перейти к оплате: ' + detail
      : 'Не удалось перейти к оплате. Проверьте соединение и нажмите ещё раз.'
  } finally {
    paying.value = false
  }
}
async function next() {
  if (step.value < steps.length - 1) {
    step.value++
    if (step.value === steps.length - 1) {
      autoScenario.value = false
      previewMode.value = 'scenario'
      await nextTick()
      experience.value?.reset()
      if (mobile.value) await openPreview()
    }
  }
}
async function goToPublication() {
  if (saved.value) return
  step.value = steps.length - 1
  if (previewOpen.value) {
    focusPublicationAfterClose = true
    closePreview()
  } else {
    await nextTick()
    publicationPanel.value?.focus({ preventScroll: true })
  }
}
async function onPreviewClosed() {
  previewClosed()
  autoScenario.value = false
  previewMode.value = 'card'
  if (!focusPublicationAfterClose) return
  focusPublicationAfterClose = false
  await nextTick()
  publicationPanel.value?.focus({ preventScroll: true })
}
function proceed(event: MouseEvent) {
  if (!hydrated.value || saving.value || checkingCreation.value || saved.value) return
  if (!authenticated.value) {
    // Let BaseDialog capture the trigger even in Safari, where a click may not focus it.
    if (event.currentTarget instanceof HTMLElement) event.currentTarget.focus({ preventScroll: true })
    signInOpen.value = true
    return
  }
  void saveInvitation()
}
async function ensureSignInEnabled() {
  if (signInStatusLoading.value || signInEnabled.value) return
  signInStatusLoading.value = true
  try { signInEnabled.value = await login.loadEnabled() }
  catch { signInError.value = 'Не удалось проверить вход через Telegram. Попробуйте ещё раз.' }
  finally { signInStatusLoading.value = false }
}
watch(signInOpen, open => { if (open) { signInError.value = ''; void ensureSignInEnabled() } })
async function handleLoginOutcome(status: TelegramLoginOutcome) {
  if (status === 'authenticated') {
    signInError.value = ''
    await completeSignIn()
    return
  }
  signInError.value = status === 'expired'
    ? 'Запрос истёк или открыт другой браузер. Начните вход заново.'
    : 'Не удалось проверить вход. Вернитесь из Telegram и повторите проверку.'
}
async function checkSignIn() {
  if (disposed) return
  await login.check(handleLoginOutcome)
}
async function beginSignIn() {
  if (signInBusy.value || login.starting.value) return
  if (!signInEnabled.value) {
    signInError.value = signInStatusLoading.value ? 'Проверяем вход через Telegram…' : 'Вход через Telegram временно недоступен.'
    void ensureSignInEnabled()
    return
  }
  signInError.value = ''
  signInBusy.value = true
  prepareSignIn()
  try {
    if (await login.begin('/constructor?telegram=return&checkout=1')) login.startPolling(handleLoginOutcome)
    else signInError.value = 'Не удалось начать вход.'
  } finally { signInBusy.value = false }
}
async function completeSignIn() {
  let creatorId = ''
  try {
    const creator = await creatorSession.load(5000)
    if (typeof creator.id === 'string') creatorId = creator.id
  } catch { /* keep dialog retryable */ }
  if (!creatorId) {
    signInOpen.value = true
    signInError.value = 'Не удалось завершить вход. Попробуйте ещё раз.'
    return
  }
  login.forgetLogin()
  authenticated.value = true
  signInOpen.value = false
  signInError.value = ''
  signedInNow.value = true
  adoptCreatorScope('creator:' + creatorId)
  try {
    assets.value = await $fetch<InvitationMedia[]>('/api/media', { timeout: 5000, retry: 0 })
  } catch { /* Do not mistake a failed library request for an empty library. */ }
  saveRecovery()
  if (step.value === steps.length - 1 && !saved.value) {
    await saveInvitation()
    if (saved.value) {
      if (!payment.value) void loadPayment()
      await nextTick()
      publicationPanel.value?.focus({ preventScroll: true })
    }
  }
}
async function resumeTelegramReturn() {
  if (telegram.active.value || disposed) return
  const returnRequested = route.query.telegram === 'return' || route.query.checkout === '1'
  if (!returnRequested && !login.hasPendingLogin()) return
  const target = login.takeReturnPath()
  if (target && !target.startsWith('/constructor')) {
    await navigateTo(target)
    return
  }
  if (authenticated.value) {
    if (returnRequested && !saved.value && atPreviewStep.value && hydrated.value && (draftStored.value || editedContent.value !== baseline.value)) {
      signedInNow.value = true
      await saveInvitation()
      if (saved.value && !payment.value) void loadPayment()
    }
    return
  }
  signInOpen.value = true
  await ensureSignInEnabled()
  if (!signInEnabled.value) return
  login.waiting.value = true
  await checkSignIn()
  if (login.waiting.value && !disposed && !signInError.value && signInOpen.value) login.startPolling(handleLoginOutcome)
}
function previous() {
  if (step.value > 0) step.value--
  autoScenario.value = false
  previewMode.value = 'card'
}
function continueEditing() {
  signInOpen.value = false
  autoScenario.value = false
  previewMode.value = 'card'
}

// Guests recover in the same tab. Verified creators also keep a device draft.
// Never serialize PIN answers, credentials, Blob URLs or local file contents.
const entry = JSON.stringify([route.query.category ?? null, route.query.template ?? null, route.query.recipient ?? null, ...(route.query.preset === undefined ? [] : [route.query.preset])])
const explicitEntry = route.query.category !== undefined || route.query.template !== undefined || route.query.recipient !== undefined || route.query.preset !== undefined
const draftNotice = ref('')
const draftStored = ref(false)
const lostMedia = ref(false)
const unverifiedMedia = ref(false)
let draftScope: string | null = null
const deviceStored = ref(false)
let deviceWritable = false
let deviceRaw: string | null = null
const baseline = ref('')
let disposed = false
let restoring = false
const storageAvailable = ref(true)
let claimGuest = false
const hasVolatile = computed(() => pending.value.length > 0 || (opening.value.mode === 'pin' && !!pin.value))
const editedContent = computed(() => contentSnapshot())
const activePreviewGuide = computed(() =>
  previewGuide.value === 'shown' && step.value < steps.length - 1 && mobile.value && editedContent.value !== baseline.value,
)
watch(activePreviewGuide, active => { if (!active && previewGuide.value === 'shown') dismissPreviewGuide() })
interface RecoveryDraft {
  templateId: string
  version: number
  theme: Theme
  background: Background
  backgroundView?: 'effects' | 'palette'
  recipient: string
  message: string
  audience: 'her' | 'him'
  step: number
  previewMode: 'scenario' | 'card'
  custom: ReturnType<typeof emptyCustomization>
  gift: GiftPlan | null
  opening: ReturnType<typeof defaultOpening>
  opensAt: string
  assetIds: string[]
  needsFiles: boolean
  creationKey?: string
}
interface RecoveryEnvelope {
  scope: string
  entry: string
  updated: number
  claimGuest: boolean
  previewGuideSeenRevision?: number
  value: RecoveryDraft
}
function snapshot(): RecoveryDraft {
  const ids = authenticated.value ? assetIds.value : []
  return {
    templateId: draft.templateId, version: draft.version, theme: draft.theme, background: draft.background, backgroundView: backgroundView.value,
    recipient: draft.recipient, message: draft.message, audience: audience.value, step: step.value,
    previewMode: previewMode.value, custom: {
      ...custom.value,
      pages: keepPagePhotos(custom.value.pages, ids),
      photos: Object.fromEntries(Object.entries(custom.value.photos).filter(([, id]) => id && ids.includes(id))),
      media_layout: persistMediaLayout(mediaLayout.value, ids),
    },
    gift: gift.value, opening: opening.value, opensAt: opensAt.value, assetIds: ids,
    needsFiles: lostMedia.value || pending.value.length > 0,
    creationKey: creationKey.value || undefined,
  }
}
function contentSnapshot(value = snapshot()) {
  // Navigation and preview controls are restored with real drafts, but do not
  // constitute editable content and must not create a draft by themselves.
  const { step: _step, previewMode: _previewMode, backgroundView: _backgroundView, ...content } = value
  return formFingerprint(content)
}
function writeDevice(raw: string | null) {
  if (!draftScope?.startsWith('creator:') || !deviceWritable) return false
  try {
    const key = deviceDraftKey(draftScope)
    if (localStorage.getItem(key) !== deviceRaw) {
      deviceWritable = false; deviceStored.value = false
      draftNotice.value = 'Черновик на устройстве изменился в другой вкладке. Эта вкладка сохраняется отдельно.'
      return false
    }
    if (raw === null) localStorage.removeItem(key)
    else localStorage.setItem(key, raw)
    deviceRaw = raw; deviceStored.value = raw !== null
    return true
  } catch {
    deviceWritable = false; deviceStored.value = false
    draftNotice.value = 'Не удалось сохранить черновик на устройстве. Проверьте сохранение в этой вкладке.'
    return false
  }
}
function forgetDraft() {
  draftStored.value = false
  try { sessionStorage.removeItem(draftKey) } catch { /* optional storage */ }
  try { localStorage.removeItem(guestClaimDraftKey) } catch { /* optional storage */ }
  if (deviceStored.value) writeDevice(null)
}
function saveRecovery() {
  if (!hydrated.value || restoring || saved.value || !selected.value) return
  const value = snapshot()
  if (contentSnapshot(value) === baseline.value) {
    if (draftStored.value) forgetDraft()
    return
  }
  if (!draftScope || !storageAvailable.value) return
  try {
    const envelope: RecoveryEnvelope = {
      scope: draftScope, entry, updated: Date.now(), claimGuest,
      previewGuideSeenRevision: previewGuide.value === 'ready' ? undefined : previewGuideRevision,
      value,
    }
    const raw = JSON.stringify(envelope)
    sessionStorage.setItem(draftKey, raw)
    draftStored.value = true
    if (deviceWritable) writeDevice(raw)
    if (draftScope === 'guest' && claimGuest) {
      try { localStorage.setItem(guestClaimDraftKey, raw) } catch { /* optional storage */ }
    }
  } catch {
    storageAvailable.value = false
    draftStored.value = false
    draftNotice.value = 'Не удалось сохранить черновик в этой вкладке. Не закрывайте страницу.'
  }
}
function prepareSignIn() {
  if (draftScope === 'guest') { claimGuest = true; saveRecovery() }
}
function adoptCreatorScope(scope: string) {
  draftScope = scope
  claimGuest = false
  try { localStorage.removeItem(guestClaimDraftKey) } catch { /* optional storage */ }
  try {
    pruneDeviceDrafts(localStorage)
    deviceRaw = localStorage.getItem(deviceDraftKey(scope))
    deviceWritable = true
    deviceStored.value = deviceRaw !== null
  } catch {
    deviceWritable = false
    deviceStored.value = false
  }
}
async function initializeDraft(scope: string | null, mediaLoaded: boolean) {
  draftScope = scope
  restoring = true
  try {
    await nextTick()
    if (disposed) return
    baseline.value = contentSnapshot()
    if (!scope) {
      storageAvailable.value = false
      draftNotice.value = 'Автосохранение недоступно: не удалось проверить аккаунт.'
      return
    }
    let raw = sessionStorage.getItem(draftKey)
    let fromGuestClaim = false
    if (!raw) {
      try {
        const claim = localStorage.getItem(guestClaimDraftKey)
        if (claim) {
          const parsed = JSON.parse(claim) as RecoveryEnvelope
          if (parsed?.scope === 'guest' && parsed.claimGuest === true && freshGuestClaim(parsed.updated)) {
            raw = claim
            fromGuestClaim = true
            sessionStorage.setItem(draftKey, claim)
          } else localStorage.removeItem(guestClaimDraftKey)
        }
      } catch {
        try { localStorage.removeItem(guestClaimDraftKey) } catch { /* optional storage */ }
      }
    }
    if (scope.startsWith('creator:')) {
      try {
        pruneDeviceDrafts(localStorage)
        deviceRaw = localStorage.getItem(deviceDraftKey(scope))
        deviceWritable = true
        if (deviceRaw) {
          let sameScope = false
          try {
            const tab = raw ? JSON.parse(raw) as RecoveryEnvelope : null
            sameScope = !!tab && freshDraft(tab.updated) && (tab.scope === scope || (tab.scope === 'guest' && tab.claimGuest))
          } catch { /* prefer valid device recovery */ }
          if (!sameScope) raw = deviceRaw
          if (fromGuestClaim) deviceStored.value = false
          else if (raw === deviceRaw) deviceStored.value = true
          else {
            deviceWritable = false
            draftNotice.value = 'В другой вкладке есть черновик. Этот сохранится отдельно.'
          }
        }
      } catch { deviceWritable = false }
    }
    if (!raw) return
    let stored: RecoveryEnvelope
    try {
      stored = JSON.parse(raw) as RecoveryEnvelope
      if (!stored || typeof stored !== 'object') throw new Error('Invalid recovery envelope')
    } catch {
      forgetDraft()
      draftNotice.value = 'Предыдущий черновик повреждён. Можно создать новый.'
      return
    }
    const claimed = scope.startsWith('creator:') && stored.scope === 'guest' && stored.claimGuest === true
    if (scope === 'guest' && typeof stored.scope === 'string' && stored.scope.startsWith('creator:') &&
      freshDraft(stored.updated)) {
      storageAvailable.value = false
      draftNotice.value = 'Войдите в прежний аккаунт, чтобы восстановить черновик. До входа автосохранение отключено.'
      return
    }
    if ((!claimed && stored.scope !== scope) || !freshDraft(stored.updated)) {
      forgetDraft()
      return
    }
    if (explicitEntry && stored.entry !== entry) {
      if (deviceRaw !== null) deviceWritable = false
      deviceStored.value = false
      return
    }
    const v = stored.value
    if (scope.startsWith('creator:') && typeof v?.creationKey === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v.creationKey)) {
      creationKey.value = v.creationKey
    }
    if (!templates.value.length) {
      storageAvailable.value = false
      draftNotice.value = 'Каталог недоступен. Черновик сохранён, обновите страницу для восстановления.'
      return
    }
    if (!v || typeof v.recipient !== 'string' || typeof v.message !== 'string' ||
      !v.background || !v.custom || !v.custom.titles || !v.custom.buttons || !v.custom.options || !v.custom.photos ||
      (v.custom.pages !== undefined && (!Array.isArray(v.custom.pages) || v.custom.pages.length > 5 || v.custom.pages.some(page => !page || typeof page.title !== 'string' || typeof page.message !== 'string' || page.title.length > 80 || page.message.length > 500 || (page.photo_id != null && typeof page.photo_id !== 'string')))) ||
      !v.opening || !['none', 'envelope', 'scheduled', 'scratch', 'pin'].includes(v.opening.mode) ||
      !Array.isArray(v.assetIds) || !v.assetIds.every(id => typeof id === 'string') ||
      !Number.isInteger(v.step) || v.step < 0 || v.step >= steps.length) {
      forgetDraft()
      draftNotice.value = 'Предыдущий черновик устарел или повреждён.'
      return
    }
    if (stored.previewGuideSeenRevision === previewGuideRevision) previewGuide.value = 'done'
    previewOutlineActive.value = true
    const template = templates.value.find(item => item.id === v.templateId && item.version === v.version)
    if (!template) {
      draft.recipient = v.recipient.slice(0, 40)
      draft.message = v.message.slice(0, 240)
      step.value = 1
      draftStored.value = true
      draftNotice.value = 'Шаблон изменился. Текст восстановлен; проверьте оформление и настройки заново.'
      lostMedia.value = v.needsFiles || v.assetIds.length > 0
      await nextTick()
      return
    }
    selectTemplate(template.id)
    audience.value = v.audience === 'him' ? 'him' : 'her'
    await nextTick()
    if (disposed) return
    if (themeAllowed(template.content.themes, v.theme)) draft.theme = v.theme
    draft.background = v.background
    backgroundView.value = v.backgroundView === 'palette' && v.background.effect !== 'none' ? 'palette' : 'effects'
    draft.recipient = v.recipient.slice(0, 40)
    draft.message = v.message.slice(0, 240)
    unverifiedMedia.value = authenticated.value && !mediaLoaded && v.assetIds.length > 0
    assetIds.value = authenticated.value ? [...new Set(v.assetIds.filter(id => unverifiedMedia.value || assets.value.some(asset => asset.id === id)))].slice(0, 5) : []
    lostMedia.value = v.needsFiles || unverifiedMedia.value || assetIds.value.length !== v.assetIds.length
    custom.value = { ...v.custom, pages: keepPagePhotos(v.custom.pages, assetIds.value), media_layout: persistMediaLayout(v.custom.media_layout ?? {}, assetIds.value) }
    if (v.gift && giftKind.value === v.gift.kind) gift.value = v.gift
    opening.value = v.opening.scratch_color === '#D9A7B8' ? { ...v.opening, scratch_color: defaultOpening().scratch_color } : v.opening
    opensAt.value = typeof v.opensAt === 'string' ? v.opensAt : ''
    pin.value = ''
    previewMode.value = 'card'
    step.value = lostMedia.value || v.opening.mode === 'pin' ? 1 : v.step
    draftStored.value = true
    const hints: string[] = []
    if (unverifiedMedia.value) hints.push('Список файлов недоступен. Обновите страницу или проверьте вложения.')
    else if (lostMedia.value) hints.push('Прикрепите недоступные файлы заново.')
    if (v.opening.mode === 'pin') hints.push('Введите PIN-код заново.')
    if (creationKey.value) hints.push('Предыдущее сохранение не подтверждено. Проверьте результат.')
    if (hints.length) draftNotice.value = hints.join(' ')
    if (deviceStored.value) sessionStorage.setItem(draftKey, raw)
    await nextTick()
    if (claimed) {
      sessionStorage.setItem(draftKey, JSON.stringify({ ...stored, scope, claimGuest: false }))
      try { localStorage.removeItem(guestClaimDraftKey) } catch { /* optional storage */ }
    }
  } catch {
    forgetDraft()
    storageAvailable.value = false
    draftNotice.value = 'Не удалось восстановить черновик.'
  } finally { restoring = false }
}
// History excludes navigation and persistence metadata; file/PIN changes start
// a new history so undo cannot resurrect a revoked Blob URL or a PIN answer.
type HistoryDraft = Omit<RecoveryDraft, 'step' | 'previewMode' | 'backgroundView' | 'needsFiles' | 'creationKey'>
const history = new DraftHistory()
const historyApplying = ref(false)
const historyBlocked = computed(() => !hydrated.value || hasVolatile.value || lostMedia.value || !!creationKey.value || saving.value || checkingCreation.value || !!saved.value)
function historySnapshot(): string {
  const { step: _step, previewMode: _preview, backgroundView: _background, needsFiles: _files, creationKey: _key, ...content } = snapshot()
  return formFingerprint(content)
}
watch([historySnapshot, historyBlocked], ([next, blocked], previous) => {
  if (restoring || historyApplying.value) return
  if (blocked || !previous?.[0] || previous[1]) history.reset(next)
  else {
    const before = JSON.parse(history.current || previous[0]) as HistoryDraft
    const after = JSON.parse(next) as HistoryDraft
    if (formFingerprint(before.assetIds) !== formFingerprint(after.assetIds)) history.reset(next)
    else {
      const changed = (Object.keys(after) as (keyof HistoryDraft)[]).filter(key => formFingerprint(before[key]) !== formFingerprint(after[key]))
      const group = changed.length === 1 && (changed[0] === 'recipient' || changed[0] === 'message') ? changed[0] : ''
      history.record(next, group)
    }
  }
}, { flush: 'post', immediate: true })
async function applyHistory(direction: 'undo' | 'redo') {
  if (historyBlocked.value || historyApplying.value) return
  const raw = direction === 'undo' ? history.undo() : history.redo()
  if (!raw) return
  const value = JSON.parse(raw) as HistoryDraft
  historyApplying.value = true; restoring = true
  try {
    audience.value = value.audience
    if (draft.templateId !== value.templateId) selectTemplate(value.templateId)
    await nextTick()
    draft.theme = value.theme; draft.background = value.background
    draft.recipient = value.recipient; draft.message = value.message
    custom.value = value.custom; gift.value = value.gift
    opening.value = value.opening; opensAt.value = value.opensAt
    await nextTick()
  } finally { restoring = false; historyApplying.value = false }
  pulsePreviewButton()
  saveRecovery()
}
function onHistoryKey(event: KeyboardEvent) {
  if (event.defaultPrevented || event.isComposing || event.altKey || !(event.ctrlKey || event.metaKey) ||
      historyBlocked.value || historyApplying.value || signInOpen.value || previewOpen.value || document.querySelector('dialog[open]')) return
  // Keep the browser's own text-editing history inside editable fields.
  if (event.target instanceof HTMLElement &&
      event.target.closest('textarea, input:not([type=checkbox],[type=radio],[type=range],[type=color],[type=button],[type=file]), [contenteditable]:not([contenteditable=false])')) return
  if (event.code === 'KeyZ' && !event.shiftKey && history.canUndo) {
    event.preventDefault()
    void applyHistory('undo')
  } else if ((event.code === 'KeyY' || (event.code === 'KeyZ' && event.shiftKey)) && history.canRedo) {
    event.preventDefault()
    void applyHistory('redo')
  }
}
watch([editedContent, pin, pending, () => formFingerprint([mediaLayout.value, custom.value.pages])], ([value]) => {
  if (!hydrated.value || restoring || !mobile.value || saved.value || saving.value || step.value === steps.length - 1 || previewOpen.value) return
  pulsePreviewButton()
  if (previewGuide.value === 'ready' && value !== baseline.value) {
    previewGuide.value = 'shown'
    previewGuideTimer = setTimeout(dismissPreviewGuide, previewGuideDuration)
  }
}, { flush: 'post' })
watch([() => JSON.stringify(snapshot()), () => previewGuide.value !== 'ready'], saveRecovery, { flush: 'post' })
function beforeUnload(event: BeforeUnloadEvent) {
  saveRecovery()
  if (!saved.value && (hasVolatile.value || saving.value || (hydrated.value && !draftStored.value && contentSnapshot() !== baseline.value))) {
    event.preventDefault()
    event.returnValue = ''
  }
}
onBeforeRouteLeave(() => {
  saveRecovery()
  if (saved.value) return true
  if (saving.value || checkingCreation.value) return false
  if (!hydrated.value || (!hasVolatile.value && (draftStored.value || contentSnapshot() === baseline.value))) return true
  return window.confirm('PIN-код, локальные файлы или несохранённые изменения могут быть потеряны. Покинуть конструктор?')
})
onMounted(() => {
  origin.value = window.location.origin
  previewReduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
  previewReduceMotion.addEventListener('change', onPreviewMotionPreference)
  window.addEventListener('keydown', onHistoryKey)
  window.addEventListener('beforeunload', beforeUnload)
  window.addEventListener('pagehide', saveRecovery)
  syncHeaderCompact()
  window.addEventListener('scroll', onHeaderScroll, { passive: true })
})
onBeforeUnmount(() => {
  window.removeEventListener('scroll', onHeaderScroll)
  if (headerScrollFrame) cancelAnimationFrame(headerScrollFrame)
  if (stageScrollFrame) cancelAnimationFrame(stageScrollFrame)
  disposed = true
  invoiceGeneration++
  clearInvoiceTimer()
  if (previewGuideTimer !== undefined) clearTimeout(previewGuideTimer)
  previewReduceMotion?.removeEventListener('change', onPreviewMotionPreference)
  stopPreviewPulse()
  window.removeEventListener('keydown', onHistoryKey)
  window.removeEventListener('beforeunload', beforeUnload)
  window.removeEventListener('pagehide', saveRecovery)
})
function confirmRecoveredMedia() {
  if (unverifiedMedia.value) {
    const discarded = assetIds.value.filter(id => !assets.value.some(asset => asset.id === id))
    setAttachedMedia(assetIds.value.filter(id => !discarded.includes(id)))
  }
  unverifiedMedia.value = false
  lostMedia.value = false
  draftNotice.value = ''
}
</script>

<template>
  <div class="ambient-page occasion-constructor" :data-mood="mood" :data-audience="audience" :data-theme="draft.theme" :data-motion-paused="motionPaused" :data-header-compact="headerCompact">
    <DecorativeBackground :config="draft.background" page />
  <main class="site-shell constructor-shell" aria-label="Конструктор открыток">
    <div ref="stageBar" class="constructor-progress" :style="{ '--stage-progress': stageProgress }">
      <SiteHeader minimal class="constructor-header" />
      <p class="sr-only" role="status">Этап {{ step + 1 }} из {{ steps.length }}. {{ steps[step] }}</p>
      <div class="constructor-progress-track" aria-hidden="true">
        <span class="constructor-progress-fill" />
        <span class="constructor-progress-marker">
          <OccasionMascot :kind="mood" :audience="audience" class="constructor-progress-mascot" still />
        </span>
      </div>
      <ol class="step-list" role="list" aria-label="Этапы создания">
        <li v-for="(label, index) in steps" :key="label" :aria-current="step === index ? 'step' : undefined">{{ label }}</li>
      </ol>
    </div>
    <BaseNotice v-if="draftNotice" kind="info" dismissible @dismiss="draftNotice = ''">{{ draftNotice }}</BaseNotice>
    <BaseNotice v-if="creationKey && !saved && step !== steps.length - 1" kind="info">
      <p>Проверьте предыдущее сохранение.</p>
      <BaseButton variant="secondary" :loading="checkingCreation" :disabled="saving" block @click="recoverCreation">Проверить сохранение</BaseButton>
      <p v-if="saveError" role="alert">{{ saveError }}</p>
    </BaseNotice>
    <p v-if="catalogError || !selected" role="status">Каталог временно недоступен или пуст.</p><div v-else class="constructor-grid" :inert="!hydrated" :aria-busy="!hydrated">
      <section id="constructor-editor" class="constructor-panel" aria-label="Настройки открытки">
        <div v-if="step === 0" class="editor-content">
          <RecipientSwitch v-model="audience" block />
          <div class="option-list" role="group" aria-label="Повод">
            <button v-for="item in visibleCategories" :key="item.id" type="button" class="option-button" :disabled="!hydrated" :aria-pressed="draft.category === item.id" @click="selectCategory(item.id)">{{ item.label }}<Check v-if="draft.category === item.id" :size="17" aria-hidden="true" /></button>
          </div>
            <div v-if="matching.length > 1" class="template-style-grid" role="group" aria-label="Шаблон">
              <button v-for="item in matching" :key="item.id" type="button" class="template-style" :disabled="!hydrated" :aria-pressed="draft.templateId === item.id" @click="selectTemplate(item.id)">
                <span class="template-style-art" :data-theme="vividTheme(item.content.default_theme)" :data-style-effect="item.content.background?.default.effect" :style="cardColorVars(item.content.colors)" aria-hidden="true"><span class="template-style-paper" /><span class="template-style-envelope" /></span>
                <strong>{{ item.content.label }}</strong>
                <small>{{ animationLabels[item.content.animation] }}</small>
                <Check v-if="draft.templateId === item.id" class="template-style-check" :size="17" aria-hidden="true" />
              </button>
            </div>
          <div class="theme-list" role="group" aria-label="Цветовая тема">
            <button v-for="theme in themeChoices" :key="theme" type="button" class="theme-button" :disabled="!hydrated || !!selected?.content.colors" :data-theme="theme" :aria-pressed="draft.theme === theme" @click="draft.theme = theme"><span class="theme-swatch" />{{ themeLabels[theme] }}</button>
          </div>
          <p v-if="selected?.content.colors" class="demo-note">У шаблона своя палитра — цвета открытки заданы в шаблоне.</p>
          <PersonalPresets v-if="authenticated" :template-id="draft.templateId" :theme="draft.theme" :background="draft.background" :opening-effect="opening.effect ?? 'confetti'" :policy="selected?.content.background ?? defaultPolicy()" :themes="selected?.content.themes ?? []" :disabled="saving || !!saved || !!creationKey" @apply="applyPreset" />
          <BackgroundEditor v-model="draft.background" v-model:view="backgroundView" :policy="selected?.content.background ?? defaultPolicy()" />

        </div>
        <div v-else-if="step === 1" class="editor-content">
          <BaseNotice v-if="lostMedia" kind="info">
            <p>Проверьте вложения: некоторые файлы не удалось восстановить. Добавьте их заново или подтвердите текущий список.</p>
            <BaseButton variant="secondary" @click="confirmRecoveredMedia">Подтвердить текущие вложения</BaseButton>
          </BaseNotice>
          <OpeningEditor v-model="opening" v-model:opens-at="opensAt" v-model:pin="pin" preview-on-select @preview-mode="previewOpeningMode" @preview-effect="previewOpeningEffect" />
          <BaseField v-model="draft.recipient" label="Имя получателя" placeholder="Например, Саша" :max-length="40" />
          <BaseField v-model="draft.message" label="Послание" placeholder="Напишите что-нибудь тёплое…" multiline :max-length="240" />
          <section v-if="branding.mediaEnabled" class="editor-content message-attachments" aria-labelledby="message-attachments-title">
            <h2 id="message-attachments-title">Файлы для открытки</h2>
            <p class="demo-note">Файлы показываются в основном послании. Фото можно назначить отдельной странице ниже.</p>
            <MediaPicker :media="null" :allow-heic="authenticated" :disabled="saving || !!saved" :error="mediaError" @select="pick" />
            <p v-if="authenticated || pending.length">Файлы для открытки: {{ assetIds.length + pending.length }}/5</p>
            <div v-for="(item, index) in pending" :key="item.id" class="media-selected"><span>{{ item.file.name }}</span><BaseButton icon-only variant="ghost" title="Удалить файл" :aria-label="'Удалить ' + item.file.name" :disabled="saving || !!saved" @click="removePending(index)"><Trash2 :size="18" aria-hidden="true" /></BaseButton></div>
            <AttachmentPicker v-if="authenticated" :model-value="assetIds" :assets="assets" :max="5 - pending.length" :disabled="saving || !!saved" @update:model-value="setAttachedMedia" />
            <MediaLayoutEditor v-model="mediaLayout" :items="mainPreviews" :disabled="saving || !!saved" />
          </section>
          <ExtraPagesEditor v-model="custom" :photos="branding.mediaEnabled ? photoChoices : undefined" :disabled="saving || !!saved" />
          <MeetingPlanEditor v-if="scenario.mode === 'invitation'" v-model="custom" :disabled="saving || !!saved" />
          <GiftPlanEditor v-else-if="gift" v-model="gift" :disabled="saving || !!saved" />
        </div>
        <div v-else ref="publicationPanel" class="editor-content" role="group" tabindex="-1" aria-label="Публикация">
          <BaseNotice v-if="openingIssue" kind="error">{{ openingIssue }}</BaseNotice>

          <div v-if="atPreviewStep && hydrated && !saved && !offerInPreview" ref="editorOffer" class="editor-content" />
                    <template v-if="authenticated && !saved">

            <BaseNotice v-if="saveError" kind="error">{{ saveError }}</BaseNotice>
            <BaseNotice v-if="lostMedia" kind="info">Вернитесь к посланию и подтвердите состав вложений.</BaseNotice>
            <BaseButton v-if="creationKey && !saved" variant="secondary" :loading="checkingCreation" :disabled="saving" block @click="recoverCreation">Проверить сохранение</BaseButton>
          </template>
          <template v-else-if="saved">
            <BaseNotice v-if="signedInNow" kind="success">Авторизация прошла успешно.</BaseNotice>
            <template v-if="savedPublished">
              <BaseNotice kind="success">Открытка опубликована.</BaseNotice>
              <template v-if="invitationLink">
                <p>Скопируйте ссылку и отправьте её получателю в своей переписке.</p>
                <NuxtLink :to="'/invite/' + saved.token" class="back-link" target="_blank" rel="noopener noreferrer">Открыть ссылку</NuxtLink>
                <input class="ui-input" aria-label="Ссылка на открытку" :value="invitationLink" readonly>
                <BaseButton block @click="copyInvitationLink">Копировать ссылку</BaseButton>
              </template>
              <NuxtLink to="/account" class="ui-button ui-button--primary ui-button--block">Мои открытки</NuxtLink>
            </template>
            <template v-else>
              <div class="publication-checkout">
                <BaseNotice v-if="payError" kind="error">{{ payError }}</BaseNotice>
                <BaseNotice v-if="paymentNotice" kind="info">{{ paymentNotice }}</BaseNotice>
                <BaseNotice v-if="payment?.mode === 'yookassa_test'" kind="info">Тестовая оплата без списания денег.</BaseNotice>
                <template v-if="paymentStatus === 'pending'">
                  <p aria-live="polite">Уточняем стоимость публикации…</p>
                </template>
                <template v-else-if="publicationAvailable && payment">
                  <BaseSegmented v-if="publicationOptions.length > 1" class="tariff-segmented" :model-value="displayedPublicationTier" :options="publicationOptions" label="Тариф публикации" :disabled="paying || invoiceOpen || !!activeOrder" @update:model-value="selectPublicationTier" />
                  <p v-if="displayedPublicationTier === 'premium'" class="demo-note">90 дней публикации · 3 платные правки уже включены</p>
                  <p v-else-if="payment.premium_available" class="demo-note">{{ payment.validity_days }} дней публикации · правки приобретаются отдельно</p>
                  <CheckoutSummary v-if="publicationPrice" class="publication-price" :label="activeOrder?.label" :amount="activeOrder?.amount_minor ?? publicationPrice.amount_minor" :old-amount="activeOrder ? activeOrder.original_amount_minor : publicationPrice.old_amount_minor" :mode="activeOrder?.mode ?? payment.mode" />
                  <p v-if="telegramPaymentBlocked" class="demo-note">Оплата Telegram Stars пока недоступна.</p>
                  <BaseNotice v-if="invoiceOpen" kind="info">Счёт открыт в Telegram. Дождитесь закрытия окна оплаты.</BaseNotice>
                  <PaymentContactField v-if="payment.mode === 'yookassa_live'" v-model="payContact" :error="payContactError" />
                  <BaseButton v-if="!activeMockOrder && !hasPendingLink" block :loading="paying || invoiceOpen" :disabled="paying || invoiceOpen || telegramPaymentBlocked || !selectedPublicationAvailable || !publicationPrice || payment.mode === 'disabled'" @click="payPublication">
                    Перейти к оплате
                  </BaseButton>
                  <template v-if="activeMockOrder">
                    <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
                    <BaseButton block :loading="paying" :disabled="paying" @click="simulatePublicationPayment('succeeded')">Подтвердить тестовую оплату</BaseButton>
                    <BaseButton variant="secondary" block :disabled="paying" @click="simulatePublicationPayment('canceled')">Отменить тестовую оплату</BaseButton>
                  </template>
                  <template v-else-if="pendingOrder && pendingOrder.status !== 'succeeded' && pendingOrder.mode !== 'mock'">
                    <div class="payment-actions">
                      <a
                        v-if="pendingOrder.confirmation_url && pendingOrder.mode !== 'telegram_stars'"
                        class="ui-button ui-button--primary"
                        :href="pendingOrder.confirmation_url"
                        rel="noreferrer"
                        @click="markPaymentVisit(pendingOrder.id)"
                      >Перейти к оплате</a>
                      <BaseButton
                        v-else-if="pendingOrder.confirmation_url && pendingOrder.mode === 'telegram_stars' && telegram.active.value"
                        variant="secondary"
                        :disabled="paying || invoiceOpen"
                        @click="openStarsInvoice(pendingOrder)"
                      >Оплатить Stars</BaseButton>
                      <BaseButton
                        v-if="['creating', 'pending'].includes(pendingOrder.status) && (pendingOrder.mode === 'telegram_stars' || hasPaymentVisit(pendingOrder.id))"
                        variant="secondary"
                        :loading="paying"
                        :disabled="paying || invoiceOpen"
                        @click="refreshPayment(pendingOrder)"
                      >Проверить оплату</BaseButton>
                    </div>
                  </template>
                </template>
                <BaseNotice v-else-if="paymentStatus === 'error' || payment?.mode === 'disabled'" kind="info">Оплата временно недоступна. Открытка сохранена в «Мои открытки» — к ней можно вернуться позже.</BaseNotice>
                <BaseNotice v-else kind="info">Актуальная стоимость будет показана перед оплатой.</BaseNotice>
              </div>
              <NuxtLink to="/account" class="ui-button ui-button--secondary ui-button--block">Мои открытки</NuxtLink>
            </template>
            <BaseNotice kind="success">Открытка сохранена.</BaseNotice>
          </template>
        </div>
        <div class="constructor-navigation" role="group" aria-label="Навигация конструктора">
          <BaseButton variant="secondary" :disabled="step === 0" @click="previous"><ArrowLeft :size="16" aria-hidden="true" /><span>Назад</span></BaseButton>
          <div ref="mobilePreviewAction" class="mobile-preview-action" :data-guide="activePreviewGuide ? '' : undefined" :data-pulse="previewPulseActive ? '' : undefined" :data-outline="previewOutlineActive ? '' : undefined" :style="{ '--preview-outline-transition': previewOutlineTransition + 'ms' }">
            <BaseButton v-if="activePreviewGuide" class="preview-guide-arrow" icon-only aria-label="Посмотреть открытку" title="Посмотреть открытку" aria-haspopup="dialog" aria-controls="mobile-preview-dialog" :style="{ '--preview-guide-lifetime': previewGuideDuration + 'ms' }" @click="openPreviewFromGuide">
              <ArrowDown :size="20" aria-hidden="true" />
            </BaseButton>
            <BaseButton class="mobile-preview-button" variant="secondary" aria-label="Предпросмотр" :disabled="!hydrated" aria-haspopup="dialog" aria-controls="mobile-preview-dialog" :aria-expanded="previewOpen" @click="openPreview">
              <Eye :size="16" aria-hidden="true" /><span>Просмотр</span>
              <svg class="preview-guide-orbit" aria-hidden="true" focusable="false">
                <rect class="preview-guide-outline" />
                <g ref="previewOrbit"><rect class="preview-guide-spark" pathLength="100" /></g>
              </svg>
            </BaseButton>
          </div>
          <BaseButton v-if="step < steps.length - 1" @click="next"><span>Далее</span><ArrowRight :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton v-else-if="!saved" class="constructor-finish-button" :loading="saving" :disabled="!hydrated || !!openingIssue || lostMedia || checkingCreation" @click="proceed"><span>{{ authenticated ? 'Сохранить открытку' : 'Далее к оформлению' }}</span><ArrowRight :size="16" aria-hidden="true" /></BaseButton>
        </div>
      </section>
      <dialog id="mobile-preview-dialog" ref="previewDialog" class="mobile-preview-dialog" :data-dragging="dragging" :data-dragged="hasDragged" :data-closing="previewClosing" :style="{ '--preview-drag': dragOffset + 'px', '--preview-backdrop': backdropOpacity }" aria-label="Предпросмотр открытки" @close="onPreviewClosed" @cancel.prevent="closePreview" @transitionend="previewTransitionEnd" />
      <Teleport to="#mobile-preview-dialog" :disabled="!mobile">
      <aside id="recipient-preview" ref="previewPanel" class="constructor-panel live-preview-panel" :data-theme="draft.theme" aria-label="Предпросмотр">
        <div class="live-preview-heading" @pointerdown="startPreviewDrag" @pointermove="movePreviewDrag" @pointerup="endPreviewDrag" @pointercancel="endPreviewDrag" @lostpointercapture="endPreviewDrag">
          <span class="mobile-preview-handle" aria-hidden="true" />
          <button type="button" class="icon-button mobile-preview-close" aria-label="Вернуться к редактированию" title="Закрыть предпросмотр" @click="closePreview"><X :size="18" aria-hidden="true" /></button>
        </div>
        <div ref="previewBody" class="live-preview-body" tabindex="0" role="region" aria-label="Содержимое предпросмотра">
        <BaseSegmented v-model="previewMode" :options="previewModes" label="Режим предпросмотра" compact />
        <PhoneMockup class="constructor-phone" :immersive="previewScratch">
          <RecipientExperience v-show="previewMode === 'scenario'" ref="experience" :draft="draft" :settings="customSettings" :preview-pin="pin" :preview-opens-at="opensAt" :media="null" :attachments="visiblePreviews" :active="previewAvailable && previewMode === 'scenario'" embedded @scratch="previewScratch = $event" />
          <section v-if="previewMode === 'card'" class="constructor-final-preview" aria-label="Готовая открытка">
            <MessageMedia :draft="draft" :items="mainPreviews" :layout="mediaLayout" :active="previewAvailable" show-separate show-audio />
            <ExtraPagesSummary :pages="custom.pages" :items="visiblePreviews" />
            <dl v-if="gift && (gift.surprise || gift.handover)" class="constructor-final-details">
              <div v-if="gift.surprise"><dt>Сюрприз</dt><dd>{{ gift.surprise }}</dd></div>
              <div v-if="gift.handover"><dt>Вручение</dt><dd>{{ gift.handover }}</dd></div>
            </dl>
          </section>
        </PhoneMockup>
        <div v-if="offerInPreview" ref="previewOffer" class="editor-content preview-offer" />
        <BaseButton v-if="atPreviewStep && hydrated && !saved && previewOpen" block @click="goToPublication">К оформлению</BaseButton>
        </div>
      </aside>
      </Teleport>
    </div>
  </main>
    <Teleport v-if="atPreviewStep && hydrated && !saved && offerTarget" :to="offerTarget">
      <BaseNotice v-if="payment?.mode === 'yookassa_test'" kind="info">Тестовая оплата без списания денег.</BaseNotice>
      <BaseNotice v-else-if="payment?.mode === 'disabled'" kind="info">Приём платежей временно недоступен. Вы можете подготовить приглашение. <NuxtLink to="/purchase" class="back-link">Тарифы и условия покупки</NuxtLink></BaseNotice>
      <p class="publication-price constructor-final-price" aria-live="polite">
        <template v-if="paymentStatus === 'pending'">Уточняем стоимость публикации…</template>
        <template v-else-if="telegram.active.value && payment?.mode !== 'mock' && !payment?.available && !payment?.premium_available">Оплата Telegram Stars пока недоступна.</template>
        <template v-else-if="payment && (payment.available || !payment.premium_available)">Публикация — <PriceAmount :amount="payment.tariff.amount_minor" :old-amount="payment.tariff.old_amount_minor" :mode="payment.mode" />, ссылка на {{ payment.validity_days }} дней.<template v-if="payment.premium_available && payment.premium"> Premium — <PriceAmount :amount="payment.premium.amount_minor" :old-amount="payment.premium.old_amount_minor" :mode="payment.mode" />, 90 дней и 3 правки.</template></template>
        <template v-else-if="payment?.premium_available && payment.premium">Premium — <PriceAmount :amount="payment.premium.amount_minor" :old-amount="payment.premium.old_amount_minor" :mode="payment.mode" />, 90 дней и 3 правки.</template>
        <template v-else>Актуальная стоимость будет показана перед оплатой.</template>
      </p>
    </Teleport>
    <BaseDialog v-model="signInOpen" title="Войти через Telegram">
      <div class="editor-content">
        <p>Войдите через Telegram, чтобы сохранить открытку и сразу перейти к оплате. Нажмите «Войти через Telegram», затем Start и «Подтвердить вход» в боте.</p>
        <BaseNotice v-if="signInError" kind="error">{{ signInError }}</BaseNotice>
        <a v-if="signInLink" :href="signInLink" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--primary ui-button--block">Открыть бота</a>
        <p v-if="signInWaiting" role="status">Ожидаем подтверждения в Telegram…</p>
        <BaseButton v-if="signInWaiting" variant="secondary" block :disabled="signInBusy || signInStatusLoading" @click="checkSignIn">Проверить вход</BaseButton>
        <BaseButton block :loading="signInBusy || signInStarting || signInStatusLoading" :disabled="signInBusy || signInStarting || signInStatusLoading || !signInEnabled" @click="beginSignIn">{{ signInWaiting ? 'Новый запрос' : 'Войти через Telegram' }}</BaseButton>
        <p v-if="!signInEnabled && !signInStatusLoading && !signInError" class="demo-note">Вход через Telegram пока не настроен. Конструктор доступен без регистрации.</p>
        <BaseButton variant="secondary" block @click="continueEditing">Продолжить редактирование</BaseButton>
      </div>
    </BaseDialog>
    <LegalFooter compact />
  </div>
</template>

<style scoped>
@property --constructor-header-height {
  syntax:"<length>";
  inherits:true;
  initial-value:0px;
}
.occasion-constructor{
  --constructor-safe-top:max(env(safe-area-inset-top,0px),var(--lovrenta-tg-top,0px));
  --constructor-header-expanded:116px;
  --constructor-logo-expanded:112;--constructor-logo-compact:52;--constructor-logo-gap:14px;
  --constructor-header-height:var(--constructor-header-expanded);
  --constructor-stage-indent:max(calc(var(--constructor-logo-compact) * 1px + var(--constructor-logo-gap)),calc(var(--ui-control-height) + 8px));
  --constructor-header-motion:.15s ease-out;
  overflow-anchor:none;background-color:var(--page);transition:background-color .45s ease,--constructor-header-height var(--constructor-header-motion)
}
.occasion-constructor[data-header-compact=true]{--constructor-header-height:0px}
.occasion-constructor[data-motion-paused=true]{--constructor-header-motion:0s}
.constructor-header{position:absolute;inset:0;z-index:1;pointer-events:none}
.constructor-header :deep(.header-inner){width:100%;height:100%;min-height:0;padding:0}
.constructor-header :deep(dialog){pointer-events:auto}
.constructor-header :deep(.brand){
  position:absolute;inset-inline-start:50%;inset-block-start:calc(2px + var(--constructor-logo-expanded) * .5px - var(--constructor-header-expanded));
  width:max-content;pointer-events:auto;translate:-50% -50%;scale:1;
  transition:inset-inline-start var(--constructor-header-motion),inset-block-start var(--constructor-header-motion),scale var(--constructor-header-motion)
}
.occasion-constructor[data-header-compact=true] .constructor-header :deep(.brand){
  inset-inline-start:calc(var(--constructor-logo-compact) * .5px);inset-block-start:50%;
  scale:calc(var(--constructor-logo-compact) / var(--constructor-logo-expanded))
}
.constructor-header :deep(.brand-icon){--constructor-logo-size:calc(var(--constructor-logo-expanded) * 1px);width:var(--constructor-logo-size);height:var(--constructor-logo-size);flex-basis:var(--constructor-logo-size)}
.constructor-header.site-header--minimal :deep(.header-account-link){
  position:absolute;inset-inline-start:0;inset-block-start:calc(2px + var(--constructor-logo-expanded) * .5px - var(--constructor-header-expanded));
  max-width:calc((100% - var(--constructor-logo-expanded) * 1px) / 2 - 6px);
  translate:0 -50%;pointer-events:auto;transition:opacity var(--constructor-header-motion),visibility var(--constructor-header-motion)
}
.occasion-constructor[data-header-compact=true] .constructor-header.site-header--minimal :deep(.header-account-link){opacity:0;visibility:hidden;pointer-events:none}
.constructor-header :deep(.header-menu-toggle){
  position:absolute;inset-inline-end:0;inset-block-start:calc(2px + var(--constructor-logo-expanded) * .5px - var(--constructor-header-expanded));
  translate:0 -50%;pointer-events:auto;transition:inset-block-start var(--constructor-header-motion);
}
.occasion-constructor[data-header-compact=true] .constructor-header :deep(.header-menu-toggle){
  inset-block-start:50%;
}
@media(prefers-reduced-motion:reduce){.occasion-constructor{--constructor-header-motion:0s;transition:none}.occasion-constructor .constructor-header :deep(.brand){animation:none}}
.constructor-grid{--constructor-panel-padding:22px;display:grid;grid-template-columns:minmax(0,1fr);gap:18px;align-items:start}
.constructor-panel{min-width:0;padding:var(--constructor-panel-padding,0px);border:1px solid var(--line);border-radius:var(--radius);background:var(--surface);box-shadow:var(--surface-shadow)}
.constructor-navigation{display:flex;gap:8px;margin-top:26px;background:var(--surface)}
.live-preview-panel{gap:12px}
.live-preview-heading{display:flex;align-items:center;justify-content:flex-end;gap:10px}
.constructor-grid > .live-preview-panel :deep(.invitation-card){pointer-events:none}
.mobile-preview-action,.mobile-preview-close,.mobile-preview-handle{display:none}
.live-preview-body{display:contents}
.mobile-preview-dialog{display:none}
.constructor-shell{
  --constructor-top:calc(var(--constructor-safe-top) + var(--constructor-header-height));
  --constructor-shell-shift:calc(var(--constructor-header-height) - var(--constructor-header-expanded));
  width:100%;
  max-width:1190px;
  padding-inline:clamp(12px,2.4vw,36px);
  inset-block-start:var(--constructor-shell-shift);
  padding-block-start:var(--constructor-header-expanded)
}
.publication-checkout{display:grid;gap:12px}
.tariff-segmented{width:100%}
#constructor-editor :deep(:focus){scroll-margin-block-start:calc(var(--constructor-top) + var(--constructor-progress-height,64px) + 8px)}
.constructor-progress{position:sticky;inset-block-start:var(--constructor-top);z-index:5;display:grid;grid-template-rows:30px auto;align-items:center;gap:3px;margin-block-end:10px;padding-block:9px 13px;padding-inline:var(--constructor-stage-indent)}
.constructor-progress::before,.constructor-header::before{
  content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;
  background:var(--page);box-shadow:0 0 0 100vmax var(--page);clip-path:inset(0 -100vmax)
}
.constructor-header::before{inset-block:auto 100%;height:var(--constructor-header-expanded);opacity:1;transition:opacity var(--constructor-header-motion)}
/* Cover the space the sticky bar travels through before the compact position settles. */
.occasion-constructor[data-header-compact=true] .constructor-progress::before{inset-block-start:calc(0px - var(--constructor-header-expanded) - var(--constructor-safe-top))}
.occasion-constructor[data-header-compact=true] .constructor-header::before{opacity:0}
.constructor-progress::after{
  content:"";position:absolute;inset:0 0 auto;z-index:0;height:10px;translate:0 -100%;pointer-events:none;
  border-image:linear-gradient(transparent,color-mix(in srgb,var(--ink) 9%,transparent)) 0 fill / 0 / 0 100vmax;
  opacity:0;transition:opacity var(--constructor-header-motion)
}
.occasion-constructor[data-header-compact=true] .constructor-progress::after{opacity:1}
.constructor-progress-track{position:relative;margin-inline:calc(100% / 6);height:5px;border-radius:999px;background:var(--line)}
.constructor-progress-fill{display:block;width:var(--stage-progress);height:100%;border-radius:inherit;background:var(--brand-primary);transition:width .42s cubic-bezier(.22,.75,.22,1)}
.constructor-progress-marker{position:absolute;inset-block-start:50%;inset-inline-start:var(--stage-progress);display:grid;place-items:center;transform:translate(-50%,-50%);transition:inset-inline-start .42s cubic-bezier(.22,.75,.22,1)}
.constructor-progress-mascot{width:32px;height:34px}
.step-list{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:0;padding:0;list-style:none;font-size:.8rem;line-height:1.2}
.step-list li{color:var(--muted);text-align:center;overflow-wrap:anywhere}
.step-list [aria-current=step]{color:var(--brand-ink);font-weight:750}
.occasion-constructor[data-motion-paused=true] :is(.constructor-progress-fill,.constructor-progress-marker){transition:none}
@media(max-width:480px){
  .constructor-grid{--constructor-panel-padding:15px}
  .step-list{min-height:2lh}
}
@media(min-width:760px){
  .constructor-grid{--constructor-panel-padding:30px;grid-template-columns:minmax(0,1fr) minmax(0,.86fr)}
  :global(html:has(.constructor-navigation)){scroll-padding-bottom:calc(var(--ui-control-height) + 32px)}
  .constructor-navigation{position:sticky;bottom:0;z-index:3;padding-block:10px}
  .constructor-navigation > :deep(.ui-button){flex:1 1 0;padding-inline:12px}
  .constructor-grid > .live-preview-panel{
    --preview-inset:calc(var(--constructor-top) + var(--constructor-progress-height,64px) + 10px);
    position:sticky;top:var(--preview-inset);scroll-margin-top:var(--preview-inset);display:flex;flex-direction:column;min-height:0;overflow:hidden;
    max-height:max(0px,calc(100dvh - max(var(--preview-inset),var(--preview-grid-top,0px) + var(--constructor-shell-shift)) - 18px));
  }
  .live-preview-heading{display:none}
  .live-preview-body{display:grid;flex:1 1 auto;min-height:0;grid-template-columns:minmax(0,1fr);grid-auto-rows:max-content;align-content:start;gap:12px;overflow-y:auto;overflow-x:hidden;overscroll-behavior-y:auto;scrollbar-gutter:stable;padding:2px 5px 2px 2px;overflow-anchor:none}
}
.editor-content:empty + .constructor-navigation{margin-top:0}
@media(max-width:759px){
  .occasion-constructor{--constructor-header-expanded:100px;--constructor-logo-expanded:96;--constructor-logo-compact:44;--constructor-logo-gap:8px}
  .constructor-progress{padding-block-start:19px}
  :global(html:has(.constructor-navigation)){
    --constructor-nav-bottom:calc(1.25rem + max(env(safe-area-inset-bottom,0px),var(--lovrenta-tg-bottom,0px)));
    --constructor-nav-reserve:calc(5rem + var(--constructor-nav-bottom));
    scroll-padding-bottom:var(--constructor-nav-reserve);
  }
  .occasion-constructor{padding-bottom:var(--constructor-nav-reserve,0px)}
  .constructor-grid > .live-preview-panel{display:none}
  .constructor-shell{z-index:2}
  .constructor-navigation{
    position:fixed;z-index:30;inset:auto 0 0;margin:0;display:grid;
    grid-template-columns:minmax(var(--ui-target-size),1fr) minmax(var(--ui-target-size),1.65fr) minmax(var(--ui-target-size),1fr);gap:6px;
    padding:8px max(12px,env(safe-area-inset-right,0px),var(--lovrenta-tg-right,0px)) var(--constructor-nav-bottom) max(12px,env(safe-area-inset-left,0px),var(--lovrenta-tg-left,0px));
  }
  .constructor-navigation:has(.constructor-finish-button){grid-template-columns:minmax(var(--ui-target-size),.9fr) minmax(var(--ui-target-size),1.35fr) minmax(var(--ui-target-size),1.85fr)}
  .constructor-navigation :deep(.ui-button){min-height:max(3.25rem,var(--ui-target-size));padding:6px;gap:5px;font-size:.9rem;line-height:1.2}
  .constructor-navigation :deep(.ui-button-content){flex-wrap:wrap;row-gap:2px}
  .constructor-navigation :deep(.ui-button-content > span){min-width:0}
  .mobile-preview-action{position:relative;display:grid;min-width:0}
  .mobile-preview-action .mobile-preview-button{border:0;padding:7px}
  .mobile-preview-action:is([data-guide],[data-pulse]) .mobile-preview-button{
    color:var(--brand-ink);
    background:color-mix(in srgb,var(--brand-primary) 8%,var(--surface));
  }
  .mobile-preview-action .preview-guide-arrow{
    --ui-control-height:var(--ui-target-size);
    position:absolute;z-index:1;inset-block-end:calc(100% + 6px);inset-inline-start:50%;translate:-50% 0;
    min-height:var(--ui-control-height);padding:0;border-radius:50%;color:var(--brand-foreground,white);
  }
  .preview-guide-orbit{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
  .preview-guide-orbit g{opacity:0;stroke-dashoffset:0}
  .preview-guide-orbit rect{
    x:1.5px;y:1.5px;width:calc(100% - 3px);height:calc(100% - 3px);rx:calc(var(--ui-button-radius) - 1.5px);
    stroke:var(--brand-primary);stroke-linecap:round;fill:none;
  }
  .preview-guide-orbit .preview-guide-outline{stroke:var(--line);stroke-width:1px}
  .mobile-preview-action[data-outline] .preview-guide-outline{stroke:var(--brand-primary);stroke-width:3px}
  .mobile-preview-action[data-pulse] .preview-guide-outline{stroke-width:1px;opacity:.5}
  .preview-guide-spark{stroke-width:1.75px;stroke-dasharray:20 80}
  .mobile-preview-dialog[open]{display:block;position:fixed;inset:auto 0 0;margin:0;width:100%;max-width:none;height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));max-height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));padding:0 0 env(safe-area-inset-bottom,0px);border:0;border-radius:var(--radius) var(--radius) 0 0;background:var(--surface);color:var(--ink);overflow:hidden;overscroll-behavior:contain;overflow-anchor:none;translate:0 var(--preview-drag,0px);transition:translate .22s cubic-bezier(.22,.75,.22,1);animation:preview-sheet-in .24s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog::backdrop{background:color-mix(in srgb,var(--ink,#382a33) 48%,transparent);opacity:var(--preview-backdrop,1);transition:opacity .22s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog[data-closing=true]{transition:translate .28s cubic-bezier(.2,.65,.3,1);pointer-events:none}
  .mobile-preview-dialog[data-closing=true]::backdrop{transition:opacity .28s cubic-bezier(.2,.65,.3,1)}
  .mobile-preview-dialog[data-dragged=true]{animation:none}
  .mobile-preview-dialog[data-dragging=true],.mobile-preview-dialog[data-dragging=true]::backdrop{transition:none}
  .mobile-preview-dialog .live-preview-panel{display:flex;flex-direction:column;height:100%;min-height:0;border:0;box-shadow:none;border-radius:0;padding:0;gap:0;position:static}
  .mobile-preview-dialog .live-preview-heading{position:relative;flex:0 0 53px;height:53px;box-sizing:border-box;gap:7px;background:var(--surface,#fff);padding:7px 12px 1px;flex-wrap:nowrap;border-bottom:1px solid var(--line);touch-action:none;user-select:none;cursor:grab}
  .mobile-preview-handle{display:block;position:absolute;top:5px;left:50%;translate:-50% 0;width:32px;height:3px;border-radius:999px;background:color-mix(in srgb,var(--ink) 24%,transparent);pointer-events:none}
  .mobile-preview-close{display:grid;flex:none;place-items:center;width:44px;height:44px;min-width:44px;min-height:44px;padding:0}
  .mobile-preview-dialog .live-preview-body{display:grid;flex:1;min-height:0;grid-template-columns:minmax(0,1fr);grid-auto-rows:max-content;align-content:start;gap:10px;padding:10px 12px 16px;overflow:auto;overscroll-behavior:contain;overflow-anchor:none}
  :global(html:has(.mobile-preview-dialog[open])){overflow:hidden}
}
@media(max-width:360px){.constructor-navigation > :deep(.ui-button .ui-button-content > svg){display:none}}
@media(max-width:759px) and (prefers-reduced-motion:no-preference){
  .occasion-constructor[data-motion-paused=false] .preview-guide-arrow{animation:preview-guide-pop var(--preview-guide-lifetime) ease-out both}
  .occasion-constructor[data-motion-paused=false] .preview-guide-outline{transition:stroke-width var(--preview-outline-transition) ease,stroke .18s ease,opacity .28s ease}
}
@media(max-width:759px) and (forced-colors:active){
  .mobile-preview-action .mobile-preview-button{border:1px solid ButtonText;padding:6px}
  .preview-guide-orbit{display:none}
}
@keyframes preview-sheet-in{from{translate:0 24px;opacity:0}to{translate:0 0;opacity:1}}
@keyframes preview-guide-pop{
  0%{opacity:0;transform:translateY(-8px)}
  6%,94%{opacity:1;transform:none}
  100%{opacity:0;transform:translateY(-4px)}
}
@media(prefers-reduced-motion:reduce){
  .mobile-preview-dialog[open],.mobile-preview-dialog[open]::backdrop,.constructor-progress-fill,.constructor-progress-marker{animation:none;transition:none}
}
</style>


<style scoped>
.message-attachments { padding-block: 14px; border-block: 1px solid var(--line); }
.constructor-final-preview { display: grid; gap: 12px; min-width: 0; }
.constructor-phone{justify-self:center}
.preview-offer{display:grid;gap:8px}
@media(min-width:760px){
  .live-preview-body > .constructor-phone{width:min(100%,300px,max(230px,calc((100dvh - 230px) * .44)))}
}
.constructor-final-details { display: grid; gap: 0; margin: 0; min-width: 0; }
.constructor-final-details > div { display: grid; gap: 4px; padding: 10px 0; min-width: 0; }
.constructor-final-details > div:not(:last-child) { border-bottom: 1px solid color-mix(in srgb, currentColor 12%, transparent); }
.constructor-final-details dt { font-weight: 700; }
.constructor-final-details dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.constructor-final-price { margin: 0; padding: 0; border: 0; font-weight: 650; }
.payment-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.payment-actions > * { flex: 1 1 180px; }
</style>
