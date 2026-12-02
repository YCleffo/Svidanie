<script setup lang="ts">
import { ArrowLeft, ArrowRight, Check, Eye, X } from '@lucide/vue'
import RecipientSwitch from '~/components/preview/RecipientSwitch.vue'
import { occasionKind, occasionPalette, preferredTheme } from '#shared/utils/occasion-palette'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { Invitation, InvitationMedia } from '#shared/types/invitations'
import { validateMedia, persistMediaLayout, mediaKey, type LocalMedia, type MediaKind, type MediaLayout } from '#shared/utils/media-preview'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import MotionToggle from '~/components/preview/MotionToggle.vue'
import { defaultPolicy } from '#shared/types/background'
import MessageMedia from '~/components/preview/MessageMedia.vue'
import MediaLayoutEditor from '~/components/preview/MediaLayoutEditor.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'
import OpeningEditor from '~/components/preview/OpeningEditor.vue'
import AttachmentPicker from '~/components/preview/AttachmentPicker.vue'
import { utcDateTime } from '#shared/utils/invitation-access'
import GiftPlanEditor from '~/components/preview/GiftPlanEditor.vue'
import MeetingPlanEditor from '~/components/preview/MeetingPlanEditor.vue'
import { defaultOpening, emptyCustomization, normalizeCustomization, openingError, defaultMeetingPlan, defaultMeetingOptions, giftKinds, meetingPlanError, type GiftPlan } from '#shared/utils/recipient-flow'
import RecipientExperience from '~/components/preview/RecipientExperience.vue'
import { animationLabels, themeLabels } from '#shared/types/catalog'
import { paymentAmount, starsPaymentConfig, type StarsConfig, type PaymentConfig } from '#shared/types/payments'
definePageMeta({ themedFooter: true })

const { categories, draft, scenario, matching, selected, selectCategory, selectTemplate, error: catalogError } = await useCatalog()
const { branding } = useBranding()
const route = useRoute()
const audience = ref<'her' | 'him'>(route.query.recipient === 'him' ? 'him' : 'her')
const mood = computed(() => occasionKind(draft.category, draft.icon))
const palette = computed(() => occasionPalette(mood.value, audience.value))
function applyAudience() {

  const theme = preferredTheme(mood.value, audience.value, selected.value?.content.themes ?? [])
  if (theme) draft.theme = theme
}
if (typeof route.query.category === 'string') selectCategory(route.query.category)
if (typeof route.query.template === 'string') selectTemplate(route.query.template)
if (route.query.recipient === 'him' || route.query.recipient === 'her') applyAudience()
watch(audience, applyAudience)
// Category changes select a recipient-appropriate default; explicit template selection preserves its authored theme.
watch(() => draft.category, applyAudience)
const hydrated = ref(false)
const mobile = ref(false)
const previewOpen = ref(false)
const dragOffset = ref(0)
const dragging = ref(false)
const hasDragged = ref(false)
const previewClosing = ref(false)
const backdropOpacity = ref(1)
let closeTimer: ReturnType<typeof setTimeout> | undefined
let dragPointer: number | null = null
let dragStartY = 0
let dragStartX = 0
function resetPreviewDrag() {
  dragPointer = null
  dragging.value = false
  dragOffset.value = 0
  backdropOpacity.value = 1
}
function startPreviewDrag(event: PointerEvent) {
  if (!mobile.value || !previewOpen.value || previewClosing.value || !event.isPrimary || event.button !== 0 || dragPointer !== null) return
  if ((event.target as HTMLElement).closest('button, a, input')) return
  dragPointer = event.pointerId
  dragStartY = event.clientY
  dragStartX = event.clientX
  dragging.value = true
  hasDragged.value = true
  const target = event.currentTarget as HTMLElement
  target.setPointerCapture(event.pointerId)
  event.preventDefault()
}
function movePreviewDrag(event: PointerEvent) {
  if (dragPointer !== event.pointerId) return
  const dy = event.clientY - dragStartY
  const dx = event.clientX - dragStartX
  if (Math.abs(dx) > 35 && Math.abs(dx) > Math.abs(dy)) { resetPreviewDrag(); return }
  dragOffset.value = Math.max(0, dy)
  backdropOpacity.value = Math.max(0, 1 - dragOffset.value / Math.max(1, previewDialog.value?.offsetHeight ?? 1))
}
function endPreviewDrag(event: PointerEvent) {
  if (dragPointer !== event.pointerId) return
  const shouldClose = event.type === 'pointerup' && dragOffset.value >= 90
  if (shouldClose) closePreview()
  else resetPreviewDrag()
}
const previewDialog = useTemplateRef<HTMLDialogElement>('previewDialog')
const previewAvailable = computed(() => !mobile.value || previewOpen.value)
let viewportQuery: MediaQueryList | undefined
let previewOrigin: HTMLElement | null = null
function updateViewport() {
  mobile.value = viewportQuery?.matches ?? false
  if (!mobile.value) finishPreviewClose()
}
onMounted(() => {
  viewportQuery = window.matchMedia('(max-width: 759px)')
  updateViewport()
  viewportQuery.addEventListener('change', updateViewport)
  hydrated.value = true
})
onBeforeUnmount(() => {
  viewportQuery?.removeEventListener('change', updateViewport)
  if (closeTimer !== undefined) clearTimeout(closeTimer)
  previewDialog.value?.close()
})
function finishPreviewClose() {
  if (closeTimer !== undefined) clearTimeout(closeTimer)
  closeTimer = undefined
  if (previewDialog.value?.open) previewDialog.value.close()
  previewOpen.value = false
  previewClosing.value = false
  resetPreviewDrag()
}
function closePreview() {
  const dialog = previewDialog.value
  if (previewClosing.value) return
  if (!dialog?.open || !mobile.value || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    finishPreviewClose()
    return
  }
  dragPointer = null
  dragging.value = false
  hasDragged.value = true
  previewClosing.value = true
  // Keep the current drag position until the exit transition moves it offscreen.
  dragOffset.value = Math.max(dragOffset.value, dialog.offsetHeight + 24)
  backdropOpacity.value = 0
  closeTimer = setTimeout(finishPreviewClose, 350)
}
function previewTransitionEnd(event: TransitionEvent) {
  if (event.target === previewDialog.value && event.propertyName === 'translate' && previewClosing.value) finishPreviewClose()
}
function previewClosed() {
  if (previewDialog.value?.open) return
  finishPreviewClose()
  if (mobile.value && previewOrigin?.isConnected) previewOrigin.focus({ preventScroll: true })
  previewOrigin = null
}
async function openPreview() {
  if (!mobile.value) {
    await nextTick()
    previewPanel.value?.scrollIntoView({ block: 'start' })
    return
  }
  if (previewDialog.value?.open) return
  previewOrigin = document.activeElement instanceof HTMLElement ? document.activeElement : null
  hasDragged.value = false
  previewOpen.value = true
  await nextTick()
  if (mobile.value && previewOpen.value && previewDialog.value && !previewDialog.value.open) previewDialog.value.showModal()
}
const constructorGrid = useTemplateRef<HTMLElement>('constructorGrid')
const editorPanel = useTemplateRef<HTMLElement>('editorPanel')
const previewPanel = useTemplateRef<HTMLElement>('previewPanel')
const stageAnchor = useTemplateRef<HTMLElement>('stageAnchor')
const previewMode = ref<'scenario' | 'card'>('scenario')
const previewModes = [{ value: 'scenario' as const, label: 'Сценарий' }, { value: 'card' as const, label: 'Открытка' }]
const experience = useTemplateRef<InstanceType<typeof RecipientExperience>>('experience')
async function showRecipient() {
  previewMode.value = 'scenario'
  await nextTick()
  experience.value?.reset()
  await openPreview()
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
const saveError = ref('')
const saved = ref<Invitation | null>(null)
const opensAt = ref('')
const pin = ref('')
const opening = ref(defaultOpening())
const openingIssue = computed(() => openingError(opening.value, opensAt.value, pin.value) || (scenario.value.mode === 'invitation' ? meetingPlanError(custom.value.meeting) : ''))
watch(opening, value => { custom.value.opening = { ...value } }, { deep: true, immediate: true })

onMounted(async () => {
  try {
    if (telegram.active.value && telegram.status.value !== 'authenticated') return
    await $fetch('/api/identity/me')
    authenticated.value = true
    assets.value = await $fetch<InvitationMedia[]>('/api/media')
  } catch { /* Anonymous preview remains available. */ }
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
  if (!authenticated.value || saving.value || saved.value) return
  if (openingIssue.value) { saveError.value = openingIssue.value; return }
  saving.value = true; saveError.value = ''
  try {
    while (pending.value.length && branding.value.mediaEnabled) {
      const item = pending.value[0]!
      const asset = await $fetch<InvitationMedia>('/api/media/' + item.kind, { method: 'POST', body: item.file, headers: { 'Content-Type': 'application/octet-stream' } })
      assets.value = [asset, ...assets.value]
      assetIds.value = [...assetIds.value, asset.id]
      const next = { ...mediaLayout.value }
      if (next[item.id]) next[asset.id] = next[item.id]!
      mediaLayout.value = Object.fromEntries(Object.entries(next).filter(([id]) => id !== item.id))
      removePending(0)
    }
    saved.value = await $fetch<Invitation>('/api/invitations', { method: 'POST', body: { template_id: draft.templateId, template_version: draft.version, content: { recipient: draft.recipient, message: draft.message, theme: draft.theme, background: draft.background, scenario: normalizeCustomization({ ...customSettings.value.scenario, media_layout: persistMediaLayout(mediaLayout.value, assetIds.value) }, []) }, media_ids: branding.value.mediaEnabled ? assetIds.value : [], opens_at: opening.value.mode === 'scheduled' && opening.value.timing === 'absolute' ? utcDateTime(opensAt.value) : null, ...(opening.value.mode === 'pin' ? { opening_pin: pin.value } : {}) } })
    pin.value = ''
  } catch { saveError.value = 'Не удалось сохранить открытку. Проверьте авторизацию, шаблон и файл.' }
  finally { saving.value = false }
}
const steps = ['Оформление', 'Послание', 'Предпросмотр'] as const
const step = ref(0)
useStableStickyPreview(constructorGrid, editorPanel, previewPanel, step, stageAnchor)
const { data: payment, execute: loadPayment, status: paymentStatus } = useAsyncData<PaymentConfig>('constructor-payment', async () => {
  const base = await $fetch<PaymentConfig>('/api/payments/config')
  return telegram.active.value && base.mode !== 'mock' ? starsPaymentConfig(await $fetch<StarsConfig>('/api/payments/stars/config')) : base
}, { server: false, immediate: false })
watch(step, value => { if (value === steps.length - 1) void loadPayment() })
function next() { if (step.value < steps.length - 1) step.value++ }
function previous() { if (step.value > 0) step.value-- }
</script>

<template>
  <div class="ambient-page occasion-constructor" :data-mood="mood" :data-audience="audience" :style="palette">
    <DecorativeBackground :config="draft.background" page />
    <SiteHeader minimal />
  <main class="site-shell constructor-shell">
    <NuxtLink to="/" class="back-link"><ArrowLeft :size="17" aria-hidden="true" /> На главную</NuxtLink>
    <div class="section-heading"><p class="eyebrow">Конструктор</p><h1>Создайте послание</h1><p>Настройте оформление и текст, затем сохраните открытку в личном кабинете.</p></div>
    <ol ref="stageAnchor" class="step-list" aria-label="Этапы">
      <li v-for="(label, index) in steps" :key="label" :aria-current="step === index ? 'step' : undefined" :class="{ active: step === index, complete: step > index }">
        <span><Check v-if="step > index" :size="14" aria-hidden="true" /><template v-else>{{ index + 1 }}</template></span>{{ label }}
      </li>
    </ol>
    <p v-if="catalogError || !selected" role="status">Каталог временно недоступен или пуст.</p><div v-else ref="constructorGrid" class="constructor-grid">
      <section id="constructor-editor" ref="editorPanel" class="editor-panel" aria-label="Настройки открытки">
        <div v-if="step === 0" class="editor-content">
          <RecipientSwitch v-model="audience" />
          <h2>Выберите повод</h2>
          <div class="option-list">
            <button v-for="item in categories" :key="item.id" type="button" class="option-button" :disabled="!hydrated" :aria-pressed="draft.category === item.id" @click="selectCategory(item.id)">{{ item.label }}<Check v-if="draft.category === item.id" :size="17" aria-hidden="true" /></button>
          </div>
                    <template v-if="matching.length > 1">
            <h2>Шаблон</h2>
            <div class="template-style-grid">
              <button v-for="item in matching" :key="item.id" type="button" class="template-style" :disabled="!hydrated" :aria-pressed="draft.templateId === item.id" @click="selectTemplate(item.id)">
                <span class="template-style-art" :data-theme="item.content.default_theme" aria-hidden="true"><span class="template-style-paper" /><span class="template-style-envelope" /></span>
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
          <BackgroundEditor v-model="draft.background" :policy="selected?.content.background ?? defaultPolicy()" />

        </div>
        <div v-else-if="step === 1" class="editor-content">
          <OpeningEditor v-model="opening" v-model:opens-at="opensAt" v-model:pin="pin" />
          <BaseField v-model="draft.recipient" label="Имя получателя" placeholder="Например, Саша" :max-length="40" />
          <BaseField v-model="draft.message" label="Послание" placeholder="Напишите что-нибудь тёплое…" multiline :max-length="240" />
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
          <h2>Как получатель увидит ваше послание</h2>
          <p v-if="scenario.mode === 'invitation'">После согласия получатель увидит ваш выбор и сможет заполнить оставленные ему детали встречи.</p>
          <p v-else-if="gift">Получатель увидит послание и сюрприз, а затем сможет выбрать подарок или оставить пожелание.</p>
          <p v-else>Получатель откроет ваше поздравление и сможет посмотреть все вложения.</p>
          <BaseNotice v-if="openingIssue" kind="error">{{ openingIssue }}</BaseNotice>
          <BaseButton :disabled="!!openingIssue" @click="showRecipient">Посмотреть глазами получателя</BaseButton>
          <p class="demo-note publication-price" aria-live="polite">
            Создание и предпросмотр бесплатны.
            <template v-if="telegram.active.value && payment?.mode !== 'mock' && !payment?.available"> Оплата Telegram Stars пока недоступна.</template><template v-else-if="payment"> Публикация — {{ paymentAmount(payment.tariff.amount_minor, payment.mode) }}, ссылка на {{ payment.validity_days }} дней.</template>
            <template v-else-if="paymentStatus === 'pending'"> Уточняем стоимость публикации…</template>
            <template v-else> Актуальная стоимость будет показана перед оплатой.</template>
          </p>
                    <template v-if="authenticated && !saved">

            <BaseNotice v-if="saveError" kind="error">{{ saveError }}</BaseNotice>
            <BaseButton :disabled="saving || !!openingIssue" @click="saveInvitation">Сохранить открытку</BaseButton>
          </template>
          <template v-else-if="saved"><BaseNotice kind="success">Открытка сохранена.</BaseNotice><NuxtLink to="/account" class="ui-button ui-button--primary">Перейти к открыткам</NuxtLink></template>
          <template v-else><p class="demo-note">Предпросмотр не сохраняется. Для публикации войдите через Telegram.</p><NuxtLink to="/account" class="back-link">Войти для сохранения</NuxtLink></template>
        </div>
        <div class="editor-actions constructor-navigation" aria-label="Навигация конструктора">
          <BaseButton variant="secondary" :disabled="step === 0" @click="previous"><ArrowLeft :size="16" aria-hidden="true" /> Назад</BaseButton>
          <BaseButton variant="secondary" class="mobile-preview-button" aria-label="Предпросмотр" :disabled="!hydrated" aria-haspopup="dialog" :aria-expanded="previewOpen" @click="openPreview"><Eye :size="16" aria-hidden="true" /> Просмотр</BaseButton>
          <BaseButton v-if="step < steps.length - 1" @click="next">Далее <ArrowRight :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton v-else @click="step = 0">К оформлению</BaseButton>
        </div>
      </section>
      <dialog id="mobile-preview-dialog" ref="previewDialog" class="mobile-preview-dialog" :data-dragging="dragging" :data-dragged="hasDragged" :data-closing="previewClosing" :style="{ '--preview-drag': dragOffset + 'px', '--preview-backdrop': backdropOpacity }" aria-label="Живой предпросмотр" @close="previewClosed" @cancel.prevent="closePreview" @transitionend="previewTransitionEnd" />
      <Teleport to="#mobile-preview-dialog" :disabled="!mobile">
      <aside id="recipient-preview" ref="previewPanel" class="preview-panel live-preview-panel" :data-theme="draft.theme" aria-label="Предпросмотр">
        <div class="live-preview-heading" @pointerdown="startPreviewDrag" @pointermove="movePreviewDrag" @pointerup="endPreviewDrag" @pointercancel="endPreviewDrag" @lostpointercapture="endPreviewDrag">
          <span class="mobile-preview-handle" aria-hidden="true" />
          <p class="eyebrow">Живой предпросмотр</p><MotionToggle /><button type="button" class="icon-button mobile-preview-close" aria-label="Вернуться к редактированию" title="Закрыть предпросмотр" @click="closePreview"><X :size="18" aria-hidden="true" /></button>
        </div>
        <div class="live-preview-body">
        <BaseSegmented v-model="previewMode" :options="previewModes" label="Режим предпросмотра" compact />
        <RecipientExperience v-show="previewMode === 'scenario'" ref="experience" :draft="draft" :settings="customSettings" :preview-pin="pin" :preview-opens-at="opensAt" :media="branding.mediaEnabled ? media : null" :attachments="branding.mediaEnabled ? previews : []" :active="previewAvailable && previewMode === 'scenario'" embedded />
        <template v-if="previewMode === 'card'">
          <MessageMedia :draft="draft" :items="branding.mediaEnabled ? allPreviews : []" :layout="mediaLayout" :active="previewAvailable" show-separate />
          <LocalMediaPreview v-for="item in branding.mediaEnabled ? allPreviews.filter(item => item.kind === 'audio') : []" :key="item.url" :media="item" :active="previewAvailable" />
        </template>
        <p class="demo-note preview-disclaimer">Изменения видны сразу. Ответы в предпросмотре не отправляются.</p>
        </div>
      </aside>
      </Teleport>
    </div>
  </main>
    <LegalFooter />
  </div>
</template>

<style scoped>
.occasion-constructor{background:var(--occasion-surface);transition:background-color .45s ease}
.occasion-constructor :deep(.brand-name){color:var(--occasion-accent)}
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
@media(min-width:760px){.live-preview-panel{position:sticky;top:18px}}
@media(max-width:759px){
  .occasion-constructor{padding-bottom:calc(70px + env(safe-area-inset-bottom,0px))}
  .constructor-grid > .live-preview-panel{display:none}
  .constructor-shell{z-index:2}
  :global(html:has(.constructor-navigation)){scroll-padding-bottom:calc(76px + env(safe-area-inset-bottom,0px))}
  .constructor-navigation{position:fixed;z-index:30;inset:auto 0 0;margin:0;display:grid;grid-template-columns:1fr 1.25fr 1fr;gap:6px;padding:8px max(12px,env(safe-area-inset-right,0px)) calc(8px + env(safe-area-inset-bottom,0px)) max(12px,env(safe-area-inset-left,0px));background:var(--surface,#fff);border-top:1px solid var(--line);box-shadow:0 -5px 22px color-mix(in srgb,var(--brand-primary) 7%,transparent)}
  .constructor-navigation :deep(.ui-button){min-width:0;min-height:42px;padding:6px 8px;gap:5px;font-size:.8rem;line-height:1.2;border-radius:11px;white-space:normal}
  .constructor-navigation :deep(.ui-button svg){flex:none}
  .constructor-navigation .mobile-preview-button{display:flex}
  .mobile-preview-dialog[open]{display:block;position:fixed;inset:auto 0 0;margin:0;width:100%;max-width:none;height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));max-height:calc(100dvh - max(14px,env(safe-area-inset-top,0px)));padding:0 0 env(safe-area-inset-bottom,0px);border:0;border-radius:22px 22px 0 0;background:var(--surface,#fff);color:var(--ink);overflow:hidden;overscroll-behavior:contain;overflow-anchor:none;translate:0 var(--preview-drag,0px);transition:translate .22s cubic-bezier(.22,.75,.22,1);animation:preview-sheet-in .24s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog::backdrop{background:color-mix(in srgb,var(--ink,#382a33) 48%,transparent);opacity:var(--preview-backdrop,1);transition:opacity .22s cubic-bezier(.22,.75,.22,1)}
  .mobile-preview-dialog[data-closing=true]{transition:translate .28s cubic-bezier(.2,.65,.3,1);pointer-events:none}
  .mobile-preview-dialog[data-closing=true]::backdrop{transition:opacity .28s cubic-bezier(.2,.65,.3,1)}
  .mobile-preview-dialog[data-dragged=true]{animation:none}
  .mobile-preview-dialog[data-dragging=true],.mobile-preview-dialog[data-dragging=true]::backdrop{transition:none}
  .mobile-preview-dialog .live-preview-panel{display:flex;flex-direction:column;height:100%;min-height:0;border:0;box-shadow:none;border-radius:0;padding:0;gap:0;position:static}
  .mobile-preview-dialog .live-preview-heading{position:relative;flex:0 0 53px;height:53px;box-sizing:border-box;gap:7px;background:var(--surface,#fff);padding:12px 12px 2px;flex-wrap:nowrap;border-bottom:1px solid var(--line);touch-action:none;user-select:none;cursor:grab}
  .mobile-preview-dialog .live-preview-heading .eyebrow{flex:1;min-width:0;font-size:.73rem;line-height:1.2;white-space:nowrap}
  .mobile-preview-dialog .live-preview-heading :deep(.ambient-toggle){flex:none;font-size:.7rem;white-space:nowrap}
  .mobile-preview-handle{display:block;position:absolute;top:5px;left:50%;translate:-50% 0;width:32px;height:3px;border-radius:999px;background:color-mix(in srgb,var(--ink) 24%,transparent);pointer-events:none}
  .mobile-preview-close{display:grid;flex:none;place-items:center;width:32px;height:32px;min-width:32px;min-height:32px;padding:0}
  .mobile-preview-dialog .live-preview-body{display:grid;flex:1;min-height:0;align-content:start;gap:10px;padding:10px 12px 16px;overflow:auto;overscroll-behavior:contain;overflow-anchor:none}
  :global(html:has(.mobile-preview-dialog[open])){overflow:hidden}
}
@keyframes preview-sheet-in{from{translate:0 24px;opacity:0}to{translate:0 0;opacity:1}}
@media(prefers-reduced-motion:reduce){.mobile-preview-dialog[open],.mobile-preview-dialog[open]::backdrop{animation:none;transition:none}}
</style>
