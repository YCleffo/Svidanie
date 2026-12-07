<script setup lang="ts">
import { ArrowLeft, ArrowRight, Check, Eye, Redo2, Undo2, X } from '@lucide/vue'
import RecipientSwitch from '~/components/preview/RecipientSwitch.vue'
import { occasionKind, occasionPalette, preferredTheme, occasionForAudience, categoryVisible } from '#shared/utils/occasion-palette'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import type { Invitation, InvitationMedia } from '#shared/types/invitations'
import { validateMedia, persistMediaLayout, mediaKey, type LocalMedia, type MediaKind, type MediaLayout } from '#shared/utils/media-preview'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import PersonalPresets from '~/components/preview/PersonalPresets.vue'
import type { VisualPreset } from '#shared/types/visual-presets'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import MotionToggle from '~/components/preview/MotionToggle.vue'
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
import { choiceFields, defaultOpening, emptyCustomization, normalizeCustomization, openingError, defaultMeetingPlan, defaultMeetingOptions, giftKinds, meetingPlanError, type GiftPlan, type OpeningEffect } from '#shared/utils/recipient-flow'
import RecipientExperience from '~/components/preview/RecipientExperience.vue'
import { animationLabels, themeLabels } from '#shared/types/catalog'
import { paymentAmount, starsPaymentConfig, type StarsConfig, type PaymentConfig } from '#shared/types/payments'
import { formFingerprint } from '#shared/utils/form-state'
import { DraftHistory } from '#shared/utils/draft-history'
import { deviceDraftKey, freshDraft, pruneDeviceDrafts, tabDraftKey as draftKey } from '#shared/utils/draft-storage'
definePageMeta({ themedFooter: true })

const { categories, templates, draft, scenario, matching, selected, selectCategory, selectTemplate, error: catalogError } = await useCatalog()
const { branding } = useBranding()
const route = useRoute()
const requestedAudience = route.query.recipient
const audience = ref<'her' | 'him'>(requestedAudience === 'him' || (requestedAudience !== 'her' && route.query.category === 'february-23') ? 'him' : 'her')
const mood = computed(() => occasionKind(draft.category, draft.icon))
const palette = computed(() => occasionPalette(mood.value, audience.value))
// The viewport scrollbar belongs to html, outside the themed page.
useHead(() => ({ htmlAttrs: { style: { '--page-scrollbar-accent': palette.value['--occasion-accent'] } } }))
const visibleCategories = computed(() => categories.value.filter(item => categoryVisible(item.id, audience.value)))
function applyAudience() {
  const category = occasionForAudience(draft.category, audience.value)
  if (category !== draft.category) selectCategory(category)

  const theme = preferredTheme(mood.value, audience.value, selected.value?.content.themes ?? [])
  if (theme) draft.theme = theme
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
const stageAnchor = useTemplateRef<HTMLElement>('stageAnchor')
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
const previewMode = ref<'scenario' | 'card'>('scenario')
const previewModes = [{ value: 'scenario' as const, label: 'Сценарий' }, { value: 'card' as const, label: 'Открытка' }]
const experience = useTemplateRef<InstanceType<typeof RecipientExperience>>('experience')
let effectPreviewRequest = 0
async function previewOpeningEffect(effect: OpeningEffect) {
  const request = ++effectPreviewRequest
  previewMode.value = 'scenario'
  await nextTick()
  if (mobile.value) await openPreview()
  await nextTick()
  if (request === effectPreviewRequest) experience.value?.previewOpeningEffect(effect)
}
const { media, error, select, clear } = useLocalMedia()
const custom = ref({ ...emptyCustomization(), meeting: defaultMeetingPlan(), options: defaultMeetingOptions(), media_layout: {} as MediaLayout } as ReturnType<typeof emptyCustomization>)
const giftKind = computed(() => scenario.value.mode === 'greeting' ? giftKinds.get(draft.category) : undefined)
const gift = ref<GiftPlan | null>(null)
watch(giftKind, kind => { gift.value = kind ? { kind, surprise: '', handover: '' } : null }, { immediate: true })
const customSettings = computed(() => ({
  ...scenario.value,
  scenario: { ...custom.value, options: scenario.value.mode === 'invitation' ? custom.value.options : {}, meeting: scenario.value.mode === 'invitation' ? custom.value.meeting : null, gift: gift.value },
}))
const telegram = useTelegram()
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
const allPreviews = computed(() => [...previews.value, ...(media.value ? [media.value] : [])])
const visiblePreviews = computed(() => branding.value.mediaEnabled ? allPreviews.value : [])
function defaultPlacement(key: string, kind: MediaKind) {
  const next = Object.fromEntries(Object.entries(mediaLayout.value).filter(([id]) => id !== key))
  if (kind !== 'audio') next[key] = kind === 'image' && !allPreviews.value.some(item => mediaKey(item) !== key && next[mediaKey(item)] === 'background') ? 'background' : 'below'
  mediaLayout.value = next
}
function removePending(index: number) {
  const item = pending.value[index]
  if (item?.preview) URL.revokeObjectURL(item.preview.url)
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
  if (value.template_id !== draft.templateId || saving.value || saved.value || creationKey.value || !policy || !selected.value?.content.themes.includes(value.theme) || !policy.effects.includes(value.background.effect) || value.background.density > policy.max_density || value.background.speed > policy.max_speed || value.background.opacity > policy.max_opacity) return
  draft.theme = value.theme
  draft.background = { ...value.background }
  opening.value = { ...opening.value, effect: value.opening_effect }
  backgroundView.value = 'effects'
}
const openingIssue = computed(() => openingError(opening.value, opensAt.value, pin.value) || (scenario.value.mode === 'invitation' ? meetingPlanError(custom.value.meeting) : ''))
watch(opening, value => { custom.value.opening = { ...value } }, { deep: true, immediate: true })

onMounted(async () => {
  let scope: string | null = null
  let mediaLoaded = false
  try {
    if (telegram.active.value && telegram.status.value !== 'authenticated') return
    const creator = await $fetch<{ id: string }>('/api/identity/me', { timeout: 5000, retry: 0 })
    authenticated.value = true
    scope = typeof creator.id === 'string' && creator.id ? 'creator:' + creator.id : null
    try {
      assets.value = await $fetch<InvitationMedia[]>('/api/media', { timeout: 5000, retry: 0 })
      mediaLoaded = true
    } catch { /* Do not mistake a failed library request for an empty library. */ }
  } catch (caught) {
    if ((caught as { statusCode?: number }).statusCode === 401) scope = 'guest'
  } finally {
    if (!disposed) {
      await initializeDraft(scope, mediaLoaded)
      hydrated.value = true
      if (creationKey.value && authenticated.value) void recoverCreation()
    }
  }
})
function pick(file: File, kind: MediaKind) {
  if (saving.value || saved.value) return
  if (!authenticated.value) { if (select(file, kind)) defaultPlacement('local', kind); return }
  mediaError.value = ''
  if (assetIds.value.length + pending.value.length >= 5) { mediaError.value = 'Можно прикрепить не больше 5 файлов.'; return }
  const issue = validateMedia(file, kind)
  const heic = kind === 'image' && /\.(heic|heif)$/i.test(file.name) && file.size > 0 && file.size <= 10 * 1024 * 1024
  if (issue && !heic) { mediaError.value = 'Формат или размер файла не поддерживается.'; return }
  const id = 'pending-' + crypto.randomUUID()
  defaultPlacement(id, kind)
  pending.value = [...pending.value, { id, file, kind, preview: heic ? null : { id, url: URL.createObjectURL(file), kind, name: file.name } }]
}
function clearPicked() { clear(); const next = { ...mediaLayout.value }; delete next.local; mediaLayout.value = next }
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
      mediaLayout.value = Object.fromEntries(Object.entries(next).filter(([id]) => id !== item.id))
      removePending(0)
    }
    if (!creationKey.value) creationKey.value = crypto.randomUUID()
    saveRecovery()
    saved.value = await $fetch<Invitation>('/api/invitations', { method: 'POST', retry: 0, timeout: 15000, headers: { 'Idempotency-Key': creationKey.value }, body: { template_id: draft.templateId, template_version: draft.version, content: { recipient: draft.recipient, message: draft.message, theme: draft.theme, background: draft.background, scenario: normalizeCustomization({ ...customSettings.value.scenario, media_layout: persistMediaLayout(mediaLayout.value, assetIds.value) }, []) }, media_ids: branding.value.mediaEnabled ? assetIds.value : [], opens_at: opening.value.mode === 'scheduled' && opening.value.timing === 'absolute' ? utcDateTime(opensAt.value) : null, ...(opening.value.mode === 'pin' ? { opening_pin: pin.value } : {}) } })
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
watch(step, () => {
  if (!import.meta.client) return
  stageAnchor.value?.scrollIntoView({ block: 'start', behavior: 'instant' })
}, { flush: 'post' })
watch(previewMode, () => { if (previewBody.value) previewBody.value.scrollTop = 0 }, { flush: 'post' })
const { data: payment, execute: loadPayment, status: paymentStatus } = useAsyncData<PaymentConfig>('constructor-payment', async () => {
  const base = await $fetch<PaymentConfig>('/api/payments/config')
  return telegram.active.value && base.mode !== 'mock' ? starsPaymentConfig(await $fetch<StarsConfig>('/api/payments/stars/config')) : base
}, { server: false, immediate: false })
watch(step, value => { if (value === steps.length - 1) void loadPayment() })
const signInOpen = ref(false)
function next() {
  if (step.value < steps.length - 1) {
    step.value++
    if (step.value === steps.length - 1) previewMode.value = 'card'
  }
}
function proceed() {
  if (!hydrated.value || saving.value || checkingCreation.value || saved.value) return
  if (!authenticated.value) { signInOpen.value = true; return }
  void saveInvitation()
}
function previous() { if (step.value > 0) step.value-- }

// Tab recovery remains the default; signed-in users may opt into device recovery.
// Never serialize PIN answers, credentials, Blob URLs or local file contents.
const initialTemplate = draft.templateId
const initialTheme = draft.theme
const initialAudience = audience.value
const entry = JSON.stringify([route.query.category ?? null, route.query.template ?? null, route.query.recipient ?? null])
const explicitEntry = route.query.category !== undefined || route.query.template !== undefined || route.query.recipient !== undefined
const draftNotice = ref('')
const draftStored = ref(false)
const lostMedia = ref(false)
const unverifiedMedia = ref(false)
let draftScope: string | null = null
const rememberDraft = ref(false)
const deviceStored = ref(false)
const deviceAvailable = ref(true)
let deviceRaw: string | null = null
const baseline = ref('')
let disposed = false
let restoring = false
const storageAvailable = ref(true)
let claimGuest = false
const hasVolatile = computed(() => !!media.value || pending.value.length > 0 || (opening.value.mode === 'pin' && !!pin.value))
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
  value: RecoveryDraft
}
function snapshot(): RecoveryDraft {
  const ids = authenticated.value ? assetIds.value : []
  return {
    templateId: draft.templateId, version: draft.version, theme: draft.theme, background: draft.background, backgroundView: backgroundView.value,
    recipient: draft.recipient, message: draft.message, audience: audience.value, step: step.value,
    previewMode: previewMode.value, custom: {
      ...custom.value,
      photos: Object.fromEntries(Object.entries(custom.value.photos).filter(([, id]) => id && ids.includes(id))),
      media_layout: persistMediaLayout(mediaLayout.value, ids),
    },
    gift: gift.value, opening: opening.value, opensAt: opensAt.value, assetIds: ids,
    needsFiles: lostMedia.value || !!media.value || pending.value.length > 0,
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
  if (!draftScope?.startsWith('creator:') || !deviceAvailable.value) return false
  try {
    const key = deviceDraftKey(draftScope)
    if (localStorage.getItem(key) !== deviceRaw) {
      rememberDraft.value = false; deviceStored.value = false
      draftNotice.value = 'Черновик на устройстве изменился в другой вкладке. Эта вкладка сохраняется отдельно.'
      return false
    }
    if (raw === null) localStorage.removeItem(key)
    else localStorage.setItem(key, raw)
    deviceRaw = raw; deviceStored.value = raw !== null
    return true
  } catch {
    deviceAvailable.value = false; rememberDraft.value = false; deviceStored.value = false
    draftNotice.value = 'Не удалось сохранить черновик на устройстве. Проверьте сохранение в этой вкладке.'
    return false
  }
}
function toggleDevice(checked: boolean) {
  if (!hydrated.value || !authenticated.value || saving.value || creationKey.value) return
  if (checked) {
    rememberDraft.value = true; saveRecovery()
  } else {
    rememberDraft.value = false
    if (deviceStored.value) writeDevice(null)
  }
}
function forgetDraft() {
  draftStored.value = false
  try { sessionStorage.removeItem(draftKey) } catch { /* optional storage */ }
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
    const envelope: RecoveryEnvelope = { scope: draftScope, entry, updated: Date.now(), claimGuest, value }
    const raw = JSON.stringify(envelope)
    sessionStorage.setItem(draftKey, raw)
    draftStored.value = true
    if (rememberDraft.value) writeDevice(raw)
  } catch {
    storageAvailable.value = false
    draftStored.value = false
    draftNotice.value = 'Не удалось сохранить черновик в этой вкладке. Не закрывайте страницу.'
  }
}
function prepareSignIn() {
  if (draftScope === 'guest') { claimGuest = true; saveRecovery() }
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
    if (scope.startsWith('creator:')) {
      try {
        pruneDeviceDrafts(localStorage)
        deviceRaw = localStorage.getItem(deviceDraftKey(scope))
        if (deviceRaw) {
          let sameScope = false
          try {
            const tab = raw ? JSON.parse(raw) as RecoveryEnvelope : null
            sameScope = !!tab && freshDraft(tab.updated) && (tab.scope === scope || (tab.scope === 'guest' && tab.claimGuest))
          } catch { /* prefer valid device recovery */ }
          if (!sameScope) raw = deviceRaw
          if (raw === deviceRaw) { rememberDraft.value = true; deviceStored.value = true }
          else draftNotice.value = 'В другой вкладке есть сохранённый черновик. Эта вкладка сохраняется отдельно.'
        }
      } catch { deviceAvailable.value = false }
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
      rememberDraft.value = false; deviceStored.value = false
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
      (v.custom.pages !== undefined && (!Array.isArray(v.custom.pages) || v.custom.pages.length > 5 || v.custom.pages.some(page => !page || typeof page.title !== 'string' || typeof page.message !== 'string' || page.title.length > 80 || page.message.length > 500))) ||
      !v.opening || !['none', 'envelope', 'scheduled', 'scratch', 'pin'].includes(v.opening.mode) ||
      !Array.isArray(v.assetIds) || !v.assetIds.every(id => typeof id === 'string') ||
      !Number.isInteger(v.step) || v.step < 0 || v.step >= steps.length) {
      forgetDraft()
      draftNotice.value = 'Предыдущий черновик устарел или повреждён.'
      return
    }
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
    if (template.content.themes.includes(v.theme)) draft.theme = v.theme
    draft.background = v.background
    backgroundView.value = v.backgroundView === 'palette' && v.background.effect !== 'none' ? 'palette' : 'effects'
    draft.recipient = v.recipient.slice(0, 40)
    draft.message = v.message.slice(0, 240)
    unverifiedMedia.value = authenticated.value && !mediaLoaded && v.assetIds.length > 0
    assetIds.value = authenticated.value ? [...new Set(v.assetIds.filter(id => unverifiedMedia.value || assets.value.some(asset => asset.id === id)))].slice(0, 5) : []
    lostMedia.value = v.needsFiles || unverifiedMedia.value || assetIds.value.length !== v.assetIds.length
    custom.value = { ...v.custom, media_layout: persistMediaLayout(v.custom.media_layout ?? {}, assetIds.value) }
    if (v.gift && giftKind.value === v.gift.kind) gift.value = v.gift
    opening.value = v.opening
    opensAt.value = typeof v.opensAt === 'string' ? v.opensAt : ''
    pin.value = ''
    previewMode.value = v.previewMode === 'card' ? 'card' : 'scenario'
    step.value = lostMedia.value || v.opening.mode === 'pin' ? 1 : v.step
    draftStored.value = true
    const hints = ['Черновик восстановлен.']
    if (unverifiedMedia.value) hints.push('Список файлов недоступен. Обновите страницу или проверьте вложения.')
    else if (lostMedia.value) hints.push('Прикрепите недоступные файлы заново.')
    if (v.opening.mode === 'pin') hints.push('Введите PIN-код заново.')
    if (creationKey.value) hints.push('Предыдущее сохранение не подтверждено. Проверьте результат.')
    draftNotice.value = hints.join(' ')
    if (deviceStored.value) sessionStorage.setItem(draftKey, raw)
    await nextTick()
    if (claimed) {
      sessionStorage.setItem(draftKey, JSON.stringify({ ...stored, scope, claimGuest: false }))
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
const historyState = ref({ undo: false, redo: false })
const historyApplying = ref(false)
const historyBlocked = computed(() => !hydrated.value || hasVolatile.value || lostMedia.value || !!creationKey.value || saving.value || checkingCreation.value || !!saved.value)
function historySnapshot(): string {
  const { step: _step, previewMode: _preview, backgroundView: _background, needsFiles: _files, creationKey: _key, ...content } = snapshot()
  return formFingerprint(content)
}
function updateHistoryState() { historyState.value = { undo: history.canUndo, redo: history.canRedo } }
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
  updateHistoryState()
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
  updateHistoryState()
  saveRecovery()
}
watch(() => JSON.stringify(snapshot()), saveRecovery, { flush: 'post' })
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
  window.addEventListener('beforeunload', beforeUnload)
  window.addEventListener('pagehide', saveRecovery)
})
onBeforeUnmount(() => {
  disposed = true
  window.removeEventListener('beforeunload', beforeUnload)
  window.removeEventListener('pagehide', saveRecovery)
})
function confirmRecoveredMedia() {
  if (unverifiedMedia.value) {
    const discarded = assetIds.value.filter(id => !assets.value.some(asset => asset.id === id))
    assetIds.value = assetIds.value.filter(id => !discarded.includes(id))
    mediaLayout.value = Object.fromEntries(Object.entries(mediaLayout.value).filter(([id]) => !discarded.includes(id)))
  }
  unverifiedMedia.value = false
  lostMedia.value = false
  draftNotice.value = ''
}
async function restartDraft() {
  if (saving.value || checkingCreation.value || saved.value) return
  const prompt = creationKey.value ? 'Предыдущее сохранение не подтверждено. Открытка уже может быть в кабинете. Очистить черновик и начать новый?' : 'Очистить черновик и начать заново?'
  if ((hasVolatile.value || draftStored.value || contentSnapshot() !== baseline.value) && !window.confirm(prompt)) return
  restoring = true
  clearPicked()
  while (pending.value.length) removePending(0)
  assetIds.value = []
  lostMedia.value = false
  unverifiedMedia.value = false
  creationKey.value = ''
  audience.value = initialAudience
  selectTemplate(initialTemplate)
  await nextTick()
  draft.theme = initialTheme
  draft.recipient = ''
  draft.message = ''
  custom.value = { ...emptyCustomization(), meeting: defaultMeetingPlan(), options: defaultMeetingOptions(), media_layout: {} }
  gift.value = giftKind.value ? { kind: giftKind.value, surprise: '', handover: '' } : null
  opening.value = defaultOpening()
  opensAt.value = ''
  pin.value = ''
  step.value = 0
  backgroundView.value = 'effects'
  previewMode.value = 'scenario'
  experience.value?.reset()
  await nextTick()
  baseline.value = contentSnapshot()
  forgetDraft()
  draftNotice.value = ''
  claimGuest = false
  restoring = false
  history.reset(historySnapshot())
  updateHistoryState()
}
</script>

<template>
  <div class="ambient-page occasion-constructor" :data-mood="mood" :data-audience="audience" :style="palette">
    <DecorativeBackground :config="draft.background" page />
    <SiteHeader minimal />
  <main class="site-shell constructor-shell">
    <div class="constructor-heading">
      <h1>Создайте послание</h1>
      <div v-if="!saved" class="draft-recovery-bar">
        <p class="demo-note" role="status">{{ !hydrated ? 'Проверяем черновик…' : !storageAvailable ? 'Автосохранение недоступно' : deviceStored ? 'Черновик сохранён на устройстве.' : draftStored ? 'Черновик сохранён в этой вкладке.' : 'Автосохранение в этой вкладке' }}</p>
        <BaseButton variant="ghost" :disabled="!hydrated || (!draftStored && !hasVolatile && contentSnapshot() === baseline && step === 0) || saving || checkingCreation" @click="restartDraft">Начать заново</BaseButton>
      </div>
    </div>
    <div v-if="hydrated && !saved" class="draft-tools">
      <div class="draft-history-actions">
        <BaseButton icon-only variant="secondary" title="Отменить изменение" aria-label="Отменить изменение" :disabled="historyBlocked || historyApplying || !historyState.undo" @click="applyHistory('undo')"><Undo2 :size="18" aria-hidden="true" /></BaseButton>
        <BaseButton icon-only variant="secondary" title="Повторить изменение" aria-label="Повторить изменение" :disabled="historyBlocked || historyApplying || !historyState.redo" @click="applyHistory('redo')"><Redo2 :size="18" aria-hidden="true" /></BaseButton>
      </div>
      <BaseSwitch v-if="authenticated && deviceAvailable" :model-value="rememberDraft" label="Сохранять на устройстве" description="До 24 часов" :disabled="saving || !!creationKey || !storageAvailable" @update:model-value="toggleDevice" />
    </div>
    <BaseNotice v-if="draftNotice" kind="info" dismissible @dismiss="draftNotice = ''">{{ draftNotice }}</BaseNotice>
    <BaseNotice v-if="creationKey && !saved && step !== steps.length - 1" kind="info">
      <p>Проверьте результат предыдущего сохранения. Если открытка уже создана, она откроется без повторной отправки.</p>
      <BaseButton variant="secondary" :loading="checkingCreation" :disabled="saving" block @click="recoverCreation">Проверить сохранение</BaseButton>
      <p v-if="saveError" role="alert">{{ saveError }}</p>
    </BaseNotice>
    <ol ref="stageAnchor" class="step-list" aria-label="Этапы">
      <li v-for="(label, index) in steps" :key="label" :aria-current="step === index ? 'step' : undefined" :class="{ active: step === index, complete: step > index }">
        <span><Check v-if="step > index" :size="14" aria-hidden="true" /><template v-else>{{ index + 1 }}</template></span>{{ label }}
      </li>
    </ol>
    <p v-if="catalogError || !selected" role="status">Каталог временно недоступен или пуст.</p><div v-else class="constructor-grid" :inert="!hydrated || historyApplying" :aria-busy="!hydrated || historyApplying">
      <section id="constructor-editor" class="editor-panel" aria-label="Настройки открытки">
        <div v-if="step === 0" class="editor-content">
          <RecipientSwitch v-model="audience" />
          <h2>Выберите повод</h2>
          <div class="option-list">
            <button v-for="item in visibleCategories" :key="item.id" type="button" class="option-button" :disabled="!hydrated" :aria-pressed="draft.category === item.id" @click="selectCategory(item.id)">{{ item.label }}<Check v-if="draft.category === item.id" :size="17" aria-hidden="true" /></button>
          </div>
                    <template v-if="matching.length > 1">
            <h2>Шаблон</h2>
            <div class="template-style-grid">
              <button v-for="item in matching" :key="item.id" type="button" class="template-style" :disabled="!hydrated" :aria-pressed="draft.templateId === item.id" @click="selectTemplate(item.id)">
                <span class="template-style-art" :data-theme="item.content.default_theme" :data-style-effect="item.content.background?.default.effect" aria-hidden="true"><span class="template-style-paper" /><span class="template-style-envelope" /></span>
                <strong>{{ item.content.label }}</strong>
                <small>{{ animationLabels[item.content.animation] }}</small>
                <Check v-if="draft.templateId === item.id" class="template-style-check" :size="17" aria-hidden="true" />
              </button>
            </div>
          </template>
          <h2>Цветовая тема</h2>
          <div class="theme-list">
            <button v-for="theme in selected?.content.themes ?? []" :key="theme" type="button" class="theme-button" :disabled="!hydrated" :data-theme="theme" :aria-pressed="draft.theme === theme" @click="draft.theme = theme"><span class="theme-swatch" />{{ themeLabels[theme] }}</button>
          </div>
          <PersonalPresets :template-id="draft.templateId" :theme="draft.theme" :background="draft.background" :opening-effect="opening.effect ?? 'confetti'" :policy="selected?.content.background ?? defaultPolicy()" :themes="selected?.content.themes ?? []" :authenticated="authenticated" :disabled="saving || !!saved || !!creationKey" @apply="applyPreset" @login="signInOpen = true" />
          <BackgroundEditor v-model="draft.background" v-model:view="backgroundView" :policy="selected?.content.background ?? defaultPolicy()" />

        </div>
        <div v-else-if="step === 1" class="editor-content">
          <BaseNotice v-if="lostMedia" kind="info">
            <p>Проверьте вложения: некоторые файлы не удалось восстановить. Добавьте их заново или подтвердите текущий список.</p>
            <BaseButton variant="secondary" @click="confirmRecoveredMedia">Подтвердить текущие вложения</BaseButton>
          </BaseNotice>
          <OpeningEditor v-model="opening" v-model:opens-at="opensAt" v-model:pin="pin" preview-on-select @preview-effect="previewOpeningEffect" />
          <BaseField v-model="draft.recipient" label="Имя получателя" placeholder="Например, Саша" :max-length="40" />
          <BaseField v-model="draft.message" label="Послание" placeholder="Напишите что-нибудь тёплое…" multiline :max-length="240" />
          <ExtraPagesEditor v-model="custom" :disabled="saving || !!saved" />
          <MediaPicker v-if="branding.mediaEnabled" :media="media" :allow-heic="authenticated" :error="mediaError || error" @select="pick" @clear="clearPicked" />
          <div v-if="authenticated && branding.mediaEnabled" class="editor-content">
            <p>Файлы для открытки: {{ assetIds.length + pending.length }}/5</p>
            <div v-for="(item, index) in pending" :key="index" class="media-selected"><span>{{ item.file.name }}</span><button type="button" :aria-label="'Удалить ' + item.file.name" :disabled="saving || !!saved" @click="removePending(index)">Удалить</button></div>
            <AttachmentPicker v-model="assetIds" :assets="assets" :max="5 - pending.length" :disabled="saving || !!saved" />
          </div>
          <MediaLayoutEditor v-if="branding.mediaEnabled" v-model="mediaLayout" :items="allPreviews" :disabled="saving || !!saved" />
          <MeetingPlanEditor v-if="scenario.mode === 'invitation'" v-model="custom" :disabled="saving || !!saved" />
          <GiftPlanEditor v-else-if="gift" v-model="gift" :disabled="saving || !!saved" />
        </div>
        <div v-else class="editor-content">
          <h2>Оформление открытки</h2>
          <p v-if="scenario.mode === 'invitation'">После согласия получатель увидит ваш выбор и сможет заполнить оставленные ему детали встречи.</p>
          <p v-else-if="gift">Получатель увидит послание и сюрприз, а затем сможет выбрать подарок или оставить пожелание.</p>
          <p v-else>Получатель откроет ваше поздравление и сможет посмотреть все вложения.</p>
          <BaseNotice v-if="openingIssue" kind="error">{{ openingIssue }}</BaseNotice>

          <BaseNotice v-if="payment?.test_environment" kind="info">Тестовая сеть Telegram Stars.</BaseNotice>
          <BaseNotice v-if="payment?.mode === 'yookassa_test'" kind="info">Тестовый магазин ЮKassa — оплата без списания реальных денег.</BaseNotice>
          <p class="publication-price constructor-final-price" aria-live="polite">
            Создание и предпросмотр бесплатны.
            <template v-if="telegram.active.value && payment?.mode !== 'mock' && !payment?.available && !payment?.premium_available"> Оплата Telegram Stars пока недоступна.</template><template v-else-if="payment && (payment.available || !payment.premium_available)"> Публикация — {{ paymentAmount(payment.tariff.amount_minor, payment.mode) }}, ссылка на {{ payment.validity_days }} дней.<template v-if="payment.premium_available && payment.premium"> Premium — {{ paymentAmount(payment.premium.amount_minor, payment.mode) }}, 90 дней и 3 правки.</template></template><template v-else-if="payment?.premium_available && payment.premium"> Premium — {{ paymentAmount(payment.premium.amount_minor, payment.mode) }}, 90 дней и 3 правки.</template>
            <template v-else-if="paymentStatus === 'pending'"> Уточняем стоимость публикации…</template>
            <template v-else> Актуальная стоимость будет показана перед оплатой.</template>
          </p>
                    <template v-if="authenticated && !saved">

            <BaseNotice v-if="saveError" kind="error">{{ saveError }}</BaseNotice>
            <BaseNotice v-if="lostMedia" kind="info">Вернитесь к посланию и подтвердите состав вложений.</BaseNotice>
            <BaseButton v-if="creationKey && !saved" variant="secondary" :loading="checkingCreation" :disabled="saving" block @click="recoverCreation">Проверить сохранение</BaseButton>
            <BaseNotice v-if="creationKey && !saved" kind="info">Повторное сохранение использует ту же операцию. Если предыдущая попытка уже завершилась, откроется ранее сохранённая открытка.</BaseNotice>
          </template>
          <template v-else-if="saved"><BaseNotice kind="success">Открытка сохранена.</BaseNotice><NuxtLink to="/account" class="ui-button ui-button--primary">Перейти к открыткам</NuxtLink></template>
          <template v-else><p class="demo-note">Для сохранения и публикации потребуется вход через Telegram. Черновик останется в этой вкладке.</p></template>
        </div>
        <div class="editor-actions constructor-navigation" aria-label="Навигация конструктора">
          <BaseButton variant="secondary" :disabled="step === 0" @click="previous"><ArrowLeft :size="16" aria-hidden="true" /> Назад</BaseButton>
          <BaseButton variant="secondary" class="mobile-preview-button" aria-label="Предпросмотр" :disabled="!hydrated" aria-haspopup="dialog" :aria-expanded="previewOpen" @click="openPreview"><Eye :size="16" aria-hidden="true" /> Просмотр</BaseButton>
          <BaseButton v-if="step < steps.length - 1" @click="next">Далее <ArrowRight :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton v-else-if="!saved" :loading="saving" :disabled="!!openingIssue || lostMedia || checkingCreation" @click="proceed">{{ authenticated ? 'Сохранить открытку' : 'Далее к оформлению' }}<ArrowRight :size="16" aria-hidden="true" /></BaseButton>
        </div>
      </section>
      <dialog id="mobile-preview-dialog" ref="previewDialog" class="mobile-preview-dialog" :data-dragging="dragging" :data-dragged="hasDragged" :data-closing="previewClosing" :style="{ '--preview-drag': dragOffset + 'px', '--preview-backdrop': backdropOpacity }" aria-label="Живой предпросмотр" @close="previewClosed" @cancel.prevent="closePreview" @transitionend="previewTransitionEnd" />
      <Teleport to="#mobile-preview-dialog" :disabled="!mobile">
      <aside id="recipient-preview" ref="previewPanel" class="preview-panel live-preview-panel" :data-theme="draft.theme" aria-label="Предпросмотр">
        <div class="live-preview-heading" @pointerdown="startPreviewDrag" @pointermove="movePreviewDrag" @pointerup="endPreviewDrag" @pointercancel="endPreviewDrag" @lostpointercapture="endPreviewDrag">
          <span class="mobile-preview-handle" aria-hidden="true" />
          <p class="eyebrow">Живой предпросмотр</p><MotionToggle /><button type="button" class="icon-button mobile-preview-close" aria-label="Вернуться к редактированию" title="Закрыть предпросмотр" @click="closePreview"><X :size="18" aria-hidden="true" /></button>
        </div>
        <div ref="previewBody" class="live-preview-body" tabindex="0" role="region" aria-label="Содержимое предпросмотра">
        <BaseSegmented v-model="previewMode" :options="previewModes" label="Режим предпросмотра" compact />
        <RecipientExperience v-show="previewMode === 'scenario'" ref="experience" :draft="draft" :settings="customSettings" :preview-pin="pin" :preview-opens-at="opensAt" :media="branding.mediaEnabled ? media : null" :attachments="branding.mediaEnabled ? previews : []" :active="previewAvailable && previewMode === 'scenario'" embedded />
        <template v-if="previewMode === 'card'">
          <section class="constructor-final-preview" aria-label="Готовая открытка">
            <MessageMedia :draft="draft" :items="visiblePreviews" :layout="mediaLayout" :active="previewAvailable" show-separate show-audio />
            <ExtraPagesSummary :pages="custom.pages" />
            <dl v-if="scenario.mode === 'invitation' && custom.meeting" class="constructor-final-details">
              <template v-for="field in choiceFields" :key="field.id">
                <div v-if="custom.meeting.owners[field.id] !== 'omitted'">
                  <dt>{{ field.label }}</dt>
                  <dd>{{ custom.meeting.owners[field.id] !== 'author' ? 'Выберет получатель' : (field.id === 'date' ? custom.meeting.values.date?.split('-').reverse().join('.') : custom.meeting.values[field.id]) || (field.id === 'place' && custom.meeting.location ? 'Точка на карте' : 'Не указано') }}
                    <template v-if="custom.meeting.owners[field.id] !== 'author'">
                      <span v-if="field.id === 'date' && custom.meeting.date_options?.some(Boolean)" class="final-choice-options">{{ custom.meeting.date_options.filter(Boolean).map(value => value.split('-').reverse().join('.')).join(', ') }}</span>
                      <span v-if="field.id === 'time' && custom.meeting.time_options?.some(Boolean)" class="final-choice-options">{{ custom.meeting.time_options.filter(Boolean).join(', ') }}</span>
                    </template>
                  </dd>
                </div>
              </template>
            </dl>
            <dl v-else-if="gift" class="constructor-final-details">
              <div v-if="gift.surprise"><dt>Сюрприз</dt><dd>{{ gift.surprise }}</dd></div>
              <div v-if="gift.handover"><dt>Вручение</dt><dd>{{ gift.handover }}</dd></div>
            </dl>
          </section>
        </template>
        <p class="demo-note preview-disclaimer">Изменения видны сразу. Ответы в предпросмотре не отправляются.</p>
        </div>
      </aside>
      </Teleport>
    </div>
  </main>
    <BaseDialog v-model="signInOpen" title="Войти через Telegram">
      <p>Войди через Telegram, чтобы сохранить открытку и перейти к публикации. Черновик сохранится в этой вкладке. PIN и незагруженные файлы может потребоваться указать заново.</p>
      <NuxtLink to="/account" class="ui-button ui-button--primary" @click="prepareSignIn">Войти через Telegram</NuxtLink>
      <BaseButton variant="secondary" block @click="signInOpen = false">Продолжить редактирование</BaseButton>
    </BaseDialog>
    <LegalFooter :audience="audience" />
  </div>
</template>

<style scoped>
.occasion-constructor{background-color:var(--occasion-surface);transition:background-color .45s ease}
@media(prefers-reduced-motion:reduce){.occasion-constructor{transition:none}}
.live-preview-panel{scroll-margin-top:16px;gap:12px;min-width:0}
.live-preview-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
.live-preview-heading .eyebrow{margin:0}
.live-preview-panel :deep(.recipient-experience){box-shadow:none;padding:12px}
.preview-disclaimer{margin:0;text-align:center}
.mobile-preview-button,.mobile-preview-close,.mobile-preview-handle{display:none}
.live-preview-body{display:contents}
.mobile-preview-dialog{display:none}
#constructor-editor,.step-list{scroll-margin-top:16px}
@media(min-width:760px){
  .constructor-grid > .live-preview-panel{position:sticky;top:18px;display:flex;flex-direction:column;max-height:max(160px,calc(100dvh - var(--preview-viewport-top,18px) - 18px));min-height:0;overflow:hidden;box-sizing:border-box}
  .live-preview-heading{flex:none}
  .live-preview-body{display:grid;flex:1 1 auto;min-height:0;grid-template-columns:minmax(0,1fr);grid-auto-rows:max-content;align-content:start;gap:12px;overflow-y:auto;overflow-x:hidden;overscroll-behavior-y:auto;scrollbar-gutter:stable;padding:2px 5px 2px 2px;overflow-anchor:none}
}
@media(max-width:759px){
  .occasion-constructor{padding-bottom:calc(70px + env(safe-area-inset-bottom,0px))}
  .constructor-grid > .live-preview-panel{display:none}
  .constructor-shell{z-index:2}
  :global(html:has(.constructor-navigation)){scroll-padding-bottom:calc(76px + env(safe-area-inset-bottom,0px))}
  .constructor-navigation{position:fixed;z-index:30;inset:auto 0 0;margin:0;display:grid;grid-template-columns:1fr 1.25fr 1fr;gap:6px;padding:8px max(12px,env(safe-area-inset-right,0px)) calc(8px + env(safe-area-inset-bottom,0px)) max(12px,env(safe-area-inset-left,0px));background:var(--surface,#fff);border-top:1px solid var(--line);box-shadow:0 -5px 22px color-mix(in srgb,var(--brand-primary) 7%,transparent)}
  .constructor-navigation :deep(.ui-button){min-width:0;min-height:44px;padding:6px 8px;gap:5px;font-size:.8rem;line-height:1.2;border-radius:11px;white-space:normal}
  .constructor-navigation :deep(.ui-button svg){flex:none}
  .constructor-navigation .mobile-preview-button{display:flex}
  .mobile-preview-dialog[open]{display:block;position:fixed;inset:auto 0 0;margin:0;width:100%;max-width:none;height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));max-height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));padding:0 0 env(safe-area-inset-bottom,0px);border:0;border-radius:22px 22px 0 0;background:var(--surface,#fff);color:var(--ink);overflow:hidden;overscroll-behavior:contain;overflow-anchor:none;translate:0 var(--preview-drag,0px);transition:translate .22s cubic-bezier(.22,.75,.22,1);animation:preview-sheet-in .24s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog::backdrop{background:color-mix(in srgb,var(--ink,#382a33) 48%,transparent);opacity:var(--preview-backdrop,1);transition:opacity .22s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog[data-closing=true]{transition:translate .28s cubic-bezier(.2,.65,.3,1);pointer-events:none}
  .mobile-preview-dialog[data-closing=true]::backdrop{transition:opacity .28s cubic-bezier(.2,.65,.3,1)}
  .mobile-preview-dialog[data-dragged=true]{animation:none}
  .mobile-preview-dialog[data-dragging=true],.mobile-preview-dialog[data-dragging=true]::backdrop{transition:none}
  .mobile-preview-dialog .live-preview-panel{display:flex;flex-direction:column;height:100%;min-height:0;border:0;box-shadow:none;border-radius:0;padding:0;gap:0;position:static}
  .mobile-preview-dialog .live-preview-heading{position:relative;flex:0 0 53px;height:53px;box-sizing:border-box;gap:7px;background:var(--surface,#fff);padding:7px 12px 1px;flex-wrap:nowrap;border-bottom:1px solid var(--line);touch-action:none;user-select:none;cursor:grab}
  .mobile-preview-dialog .live-preview-heading .eyebrow{flex:1;min-width:0;font-size:.73rem;line-height:1.2;overflow-wrap:normal;white-space:normal}
  .mobile-preview-dialog .live-preview-heading :deep(.ambient-toggle){flex:none;font-size:.7rem;white-space:nowrap;padding-inline:4px}
  .mobile-preview-handle{display:block;position:absolute;top:5px;left:50%;translate:-50% 0;width:32px;height:3px;border-radius:999px;background:color-mix(in srgb,var(--ink) 24%,transparent);pointer-events:none}
  .mobile-preview-close{display:grid;flex:none;place-items:center;width:44px;height:44px;min-width:44px;min-height:44px;padding:0}
  .mobile-preview-dialog .live-preview-body{display:grid;flex:1;min-height:0;grid-template-columns:minmax(0,1fr);grid-auto-rows:max-content;align-content:start;gap:10px;padding:10px 12px 16px;overflow:auto;overscroll-behavior:contain;overflow-anchor:none}
  :global(html:has(.mobile-preview-dialog[open])){overflow:hidden}
}
@keyframes preview-sheet-in{from{translate:0 24px;opacity:0}to{translate:0 0;opacity:1}}
@media(prefers-reduced-motion:reduce){.mobile-preview-dialog[open],.mobile-preview-dialog[open]::backdrop{animation:none;transition:none}}
</style>


<style scoped>
.constructor-final-preview { display: grid; gap: 12px; min-width: 0; }
.final-choice-options { display: block; margin-top: 4px; overflow-wrap: anywhere; color: var(--muted); }
.constructor-final-details { display: grid; gap: 0; margin: 0; min-width: 0; }
.constructor-final-details > div { display: grid; gap: 4px; padding: 10px 0; min-width: 0; }
.constructor-final-details > div:not(:last-child) { border-bottom: 1px solid color-mix(in srgb, currentColor 12%, transparent); }
.constructor-final-details dt { font-weight: 700; }
.constructor-final-details dd { margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
.constructor-final-price { margin: 0; padding-block: 12px; border-block-start: 1px solid color-mix(in srgb, currentColor 12%, transparent); font-weight: 650; }
</style>
