<script setup lang="ts">
import { ArrowLeft, ArrowRight, Check } from '@lucide/vue'
import RecipientSwitch from '~/components/preview/RecipientSwitch.vue'
import { occasionKind, occasionPalette, preferredTheme } from '#shared/utils/occasion-palette'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import LegalFooter from '~/components/layout/LegalFooter.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { Invitation, InvitationMedia } from '#shared/types/invitations'
import { validateMedia, type LocalMedia, type MediaKind } from '#shared/utils/media-preview'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import MotionToggle from '~/components/preview/MotionToggle.vue'
import { defaultPolicy } from '#shared/types/background'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import MediaPicker from '~/components/ui/MediaPicker.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'
import OpeningEditor from '~/components/preview/OpeningEditor.vue'
import AttachmentPicker from '~/components/preview/AttachmentPicker.vue'
import { utcDateTime } from '#shared/utils/invitation-access'
import ScenarioEditor from '~/components/preview/ScenarioEditor.vue'
import MeetingPlanEditor from '~/components/preview/MeetingPlanEditor.vue'
import { defaultOpening, emptyCustomization, normalizeCustomization, openingError, defaultMeetingPlan, meetingPlanError } from '#shared/utils/recipient-flow'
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
onMounted(() => { hydrated.value = true })
const constructorGrid = useTemplateRef<HTMLElement>('constructorGrid')
const editorPanel = useTemplateRef<HTMLElement>('editorPanel')
const previewPanel = useTemplateRef<HTMLElement>('previewPanel')
const stageAnchor = useTemplateRef<HTMLElement>('stageAnchor')
const previewMode = ref<'scenario' | 'card'>('scenario')
const previewModes = [{ value: 'scenario' as const, label: 'Сценарий' }, { value: 'card' as const, label: 'Открытка' }]
const experience = useTemplateRef<InstanceType<typeof RecipientExperience>>('experience')
function jumpPreview() { nextTick(() => document.getElementById('recipient-preview')?.scrollIntoView({ block: 'start' })) }
async function showRecipient() {
  previewMode.value = 'scenario'
  await nextTick()
  experience.value?.reset()
  jumpPreview()
}
function backToEditor() { document.getElementById('constructor-editor')?.scrollIntoView({ block: 'start' }) }
const { media, error, select, clear } = useLocalMedia()
const custom = ref({ ...emptyCustomization(), meeting: defaultMeetingPlan() } as ReturnType<typeof emptyCustomization>)
const previewMedia = computed(() => media.value ? { ...media.value, id: 'local-preview' } : null)
const customDraft = computed(() => ({ ...draft, title: custom.value.titles.message?.trim() || draft.title }))
const customSettings = computed(() => ({ ...scenario.value, scenario: custom.value }))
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
const imageChoices = computed(() => branding.value.mediaEnabled ? [
  ...assetIds.value.filter(id => assets.value.some(a => a.id === id && a.kind === 'image')).map(id => ({ id, label: 'Фото ' + id.slice(0,8) })),
  ...pending.value.filter(item => item.kind === 'image').map(item => ({ id: item.id, label: item.file.name })),
  ...(previewMedia.value?.kind === 'image' ? [{ id: 'local-preview', label: previewMedia.value.name }] : []),
] : [])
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
  if (!authenticated.value) { select(file, kind); return }
  mediaError.value = ''
  if (assetIds.value.length + pending.value.length >= 5) { mediaError.value = 'Можно прикрепить не больше 5 файлов.'; return }
  const issue = validateMedia(file, kind)
  const heic = kind === 'image' && /\.(heic|heif)$/i.test(file.name) && file.size > 0 && file.size <= 10 * 1024 * 1024
  if (issue && !heic) { mediaError.value = 'Формат или размер файла не поддерживается.'; return }
  const id = 'pending-' + crypto.randomUUID()
  pending.value = [...pending.value, { id, file, kind, preview: heic ? null : { id, url: URL.createObjectURL(file), kind, name: file.name } }]
}
function clearPicked() { clear() }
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
      for (const stage of Object.keys(custom.value.photos) as (keyof typeof custom.value.photos)[]) {
        if (custom.value.photos[stage] === item.id) custom.value.photos[stage] = asset.id
      }
      removePending(0)
    }
    saved.value = await $fetch<Invitation>('/api/invitations', { method: 'POST', body: { template_id: draft.templateId, template_version: draft.version, content: { recipient: draft.recipient, message: draft.message, theme: draft.theme, background: draft.background, scenario: normalizeCustomization(custom.value, branding.value.mediaEnabled ? assetIds.value.filter(id => assets.value.some(a => a.id === id && a.kind === 'image')) : []) }, media_ids: branding.value.mediaEnabled ? assetIds.value : [], opens_at: opening.value.mode === 'scheduled' && opening.value.timing === 'absolute' ? utcDateTime(opensAt.value) : null, ...(opening.value.mode === 'pin' ? { opening_pin: pin.value } : {}) } })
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
          <MeetingPlanEditor v-if="scenario.mode === 'invitation'" v-model="custom" :disabled="saving || !!saved" />
          <ScenarioEditor v-model="custom" :mode="scenario.mode" :images="imageChoices" :disabled="saving || !!saved" />
        </div>
        <div v-else class="editor-content">
          <h2>Как получатель увидит ваше послание</h2>
          <p v-if="scenario.mode === 'invitation'">После согласия получатель увидит ваш выбор и сможет заполнить оставленные ему детали встречи.</p>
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
        <button type="button" class="back-link mobile-preview-link" @click="jumpPreview">К живому предпросмотру <ArrowRight :size="15" /></button>
        <div class="editor-actions">
          <BaseButton variant="secondary" :disabled="step === 0" @click="previous"><ArrowLeft :size="17" aria-hidden="true" /> Назад</BaseButton>
          <BaseButton v-if="step < steps.length - 1" @click="next">Далее <ArrowRight :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton v-else @click="step = 0">К оформлению</BaseButton>
        </div>
      </section>
      <aside id="recipient-preview" ref="previewPanel" class="preview-panel live-preview-panel" :data-theme="draft.theme" aria-label="Предпросмотр">
        <div class="live-preview-heading"><p class="eyebrow">Живой предпросмотр</p><MotionToggle /></div>
        <BaseSegmented v-model="previewMode" :options="previewModes" label="Режим предпросмотра" compact />
        <RecipientExperience v-show="previewMode === 'scenario'" ref="experience" :draft="customDraft" :settings="customSettings" :preview-pin="pin" :preview-opens-at="opensAt" :media="branding.mediaEnabled ? previewMedia : null" :attachments="branding.mediaEnabled ? previews : []" embedded />
        <template v-if="previewMode === 'card'">
          <InvitationCard :draft="customDraft" />
          <LocalMediaPreview v-if="branding.mediaEnabled && media" :media="media" />
          <LocalMediaPreview v-for="item in branding.mediaEnabled ? previews : []" :key="item.url" :media="item" />
        </template>
        <p class="demo-note preview-disclaimer">Изменения видны сразу. Ответы в предпросмотре не отправляются.</p>
        <button type="button" class="back-link mobile-preview-return" @click="backToEditor">Вернуться к редактированию</button>
      </aside>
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
.mobile-preview-link,.mobile-preview-return{align-self:center;justify-self:center}
#constructor-editor,.step-list{scroll-margin-top:16px}
@media(min-width:760px){.mobile-preview-link{display:none}.mobile-preview-return{display:none}.live-preview-panel{position:sticky;top:18px}}
@media(max-width:759px){.mobile-preview-link{display:flex;justify-content:center;margin-top:16px}}
</style>
