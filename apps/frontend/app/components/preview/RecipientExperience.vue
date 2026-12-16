<script setup lang="ts">
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import MeetingTiles from './MeetingTiles.vue'
import BaseLocationPicker from '~/components/ui/BaseLocationPicker.vue'
import LocationLinks from '~/components/ui/LocationLinks.vue'
import MeetingCalendar from './MeetingCalendar.vue'
import { Gift, Heart, MailOpen, RotateCcw, ArrowRight } from '@lucide/vue'
import DecorativeBackground from './DecorativeBackground.vue'
import OccasionMascot from './OccasionMascot.vue'
import CelebrationBurst from './CelebrationBurst.vue'
import MotionToggle from './MotionToggle.vue'
import ScratchReveal from './ScratchReveal.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { MeetingLocation, RecipientReply } from '#shared/types/invitations'
import BaseButton from '~/components/ui/BaseButton.vue'
import MessageMedia from './MessageMedia.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'
import { occasionKind } from '#shared/utils/occasion-palette'
import type { PreviewDraft } from '#shared/utils/invitation-preview'
import { splitMedia, type LocalMedia } from '#shared/utils/media-preview'
import { choiceFields, giftProfiles, meetingAnswers, transition, buttonLabels, visibleExtraPages, extraPagePhoto, messageAttachments, type ChoiceKey, type OpeningEffect, type FlowEvent, type RecipientAnswer, type RecipientStep, type ScenarioSettings } from '#shared/utils/recipient-flow'

const props = withDefaults(defineProps<{ draft: PreviewDraft, settings: ScenarioSettings, media: LocalMedia | null, attachments?: LocalMedia[], previewPin?: string, previewOpensAt?: string, embedded?: boolean, active?: boolean, live?: boolean, answered?: boolean, openRequest?: () => Promise<void>, replyRequest?: (reply: RecipientReply) => Promise<void> }>(), { active: true, attachments: undefined, previewPin: undefined, previewOpensAt: undefined, openRequest: undefined, replyRequest: undefined })
const mood = computed(() => occasionKind(props.draft.category, props.draft.icon))
type ExperienceStep = RecipientStep | 'media' | 'extra-page'
const viewingPhases = ['Открытие', 'Просмотр', 'Финал'] as const
const phaseByStep = {
  opening: 0,
  message: 1, 'extra-page': 1, media: 1, decision: 1, preferences: 1, gift: 1, wish: 1,
  accepted: 2, declined: 2, finished: 2,
} satisfies Record<ExperienceStep, 0 | 1 | 2>
const pageIndex = ref(0)
const pages = computed(() => visibleExtraPages(props.settings.scenario?.pages))
const currentPage = computed(() => pages.value[pageIndex.value])
const step = ref<ExperienceStep>('opening')
const opening = computed(() => props.settings.scenario?.opening)
const previewAnswer = ref('')
const previewPinError = ref(false)
const envelopeMoving = ref(false)
const motionPaused = useState('ambient-disabled', () => false)
const now = ref(0)
const deadline = ref(0)
const timerValid = computed(() => Number.isFinite(deadline.value) && deadline.value > 0 && (opening.value?.timing !== 'on_open' || (Number.isInteger(opening.value.delay_seconds) && opening.value.delay_seconds >= 60 && opening.value.delay_seconds <= 86400)))
const remaining = computed(() => timerValid.value ? Math.max(0, Math.ceil((deadline.value - now.value) / 1000)) : 0)
const previewRun = ref(0)
const countdown = computed(() => [Math.floor(remaining.value / 3600), Math.floor(remaining.value / 60) % 60, remaining.value % 60].map(value => String(value).padStart(2, '0')).join(':'))
let clock: ReturnType<typeof setInterval> | undefined
let envelopeTimer: ReturnType<typeof setTimeout> | undefined
function stopOpeningTimers() {
  if (clock) clearInterval(clock)
  if (envelopeTimer) clearTimeout(envelopeTimer)
  clock = undefined
  envelopeTimer = undefined
  envelopeMoving.value = false
}
function startOpening() {
  stopOpeningTimers()
  if (opening.value?.mode === 'none' || (props.live && ['scheduled', 'pin'].includes(opening.value?.mode ?? ''))) { void go('open'); return }
  if (!props.live && opening.value?.mode === 'scheduled') {
    now.value = Date.now()
    deadline.value = opening.value.timing === 'on_open' ? now.value + opening.value.delay_seconds * 1000 : Date.parse(props.previewOpensAt ?? '')

    clock = setInterval(() => { now.value = Date.now() }, 250)
  }
}
function openEnvelope() {
  if (busy.value || envelopeMoving.value) return
  if (motionPaused.value || window.matchMedia('(prefers-reduced-motion: reduce)').matches) { void go('open'); return }
  envelopeMoving.value = true
  const host = root.value?.getBoundingClientRect()
  const envelope = stageElement.value?.querySelector('.opening-envelope')?.getBoundingClientRect()
  burstOrigin.value = host && envelope ? { x: envelope.left + envelope.width / 2 - host.left, y: envelope.top + envelope.height * .32 - host.top } : undefined
  envelopeBurst.value = true
  openingBurst.value = true
  burstEffect.value = opening.value?.effect ?? 'confetti'
  burst.value++
  envelopeTimer = setTimeout(() => { envelopeMoving.value = false; void go('open') }, 360)
}
function checkPreviewPin() {
  previewPinError.value = !/^[0-9]{1,8}$/.test(props.previewPin ?? '') || previewAnswer.value !== props.previewPin
  if (!previewPinError.value) { previewAnswer.value = ''; void go('open') }
}
onMounted(startOpening)
onBeforeUnmount(stopOpeningTimers)
const burst = ref(0)
const envelopeBurst = ref(false)
const openingBurst = ref(false)
const burstEffect = ref<OpeningEffect>('confetti')
const burstOrigin = ref<{ x: number, y: number }>()
watch(step, (value, previous) => {
  if (['message', 'wish', 'accepted', 'finished'].includes(value) && !props.answered) {
    if (previous === 'opening' && value === 'message' && opening.value?.mode === 'envelope' && envelopeBurst.value) return
    envelopeBurst.value = previous === 'opening' && value === 'message' && (!opening.value || opening.value.mode === 'envelope')
    openingBurst.value = previous === 'opening' && value === 'message'
    burstEffect.value = openingBurst.value ? opening.value?.effect ?? 'confetti' : 'confetti'
    burstOrigin.value = undefined
    burst.value++
  }
})
const stageElement = useTemplateRef<HTMLElement>('stageElement')
const root = useTemplateRef<HTMLElement>('root')
let focusNext = false
watch(step, async () => {
  if (props.embedded && !focusNext) return
  focusNext = false
  await nextTick()
  const heading = stageElement.value?.querySelector<HTMLElement>('h2')
  if (heading) {
    heading.setAttribute('tabindex', '-1')
    heading.focus({ preventScroll: true })
    if (step.value === 'declined' && !props.embedded) heading.scrollIntoView({ block: 'center', behavior: 'instant' })
  }
})
const answers = ref<RecipientAnswer>({})
const location = ref<MeetingLocation | null>(null)
const customization = computed(() => props.settings.scenario)
const gift = computed(() => props.settings.mode === 'greeting' ? customization.value?.gift : null)
const giftProfile = computed(() => gift.value ? giftProfiles[gift.value.kind] : null)
const giftChoice = ref('')
const customGiftChoice = ref('')
const giftNote = ref('')
function chooseGift(choice: string) {
  giftChoice.value = giftChoice.value === choice ? '' : choice
  customGiftChoice.value = ''
}
function title(fallback: string) { return (step.value === 'media' || step.value === 'extra-page' ? undefined : customization.value?.titles[step.value]?.trim()) || fallback }
function button(event: FlowEvent) { return customization.value?.buttons[event]?.trim() || buttonLabels[event] }
const mediaItems = computed(() => [...(props.attachments ?? []), ...(props.media ? [props.media] : [])])
const stagePhoto = computed(() => step.value === 'media' || step.value === 'extra-page' ? undefined : mediaItems.value.find(item => item.kind === 'image' && item.id && item.id === customization.value?.photos[step.value as RecipientStep]))
const pagePhoto = computed(() => extraPagePhoto(currentPage.value, mediaItems.value))
const generalMedia = computed(() => messageAttachments(mediaItems.value, customization.value))
const mediaLayout = computed(() => splitMedia(generalMedia.value, customization.value?.media_layout))
watch(() => mediaLayout.value.separate.length, count => { if (!count && step.value === 'media') step.value = 'message' })
watch(() => pages.value.length, count => { if (!count && step.value === 'extra-page') step.value = 'message'; pageIndex.value = Math.max(0, Math.min(pageIndex.value, count - 1)) })
const messageDraft = computed(() => ({ ...props.draft, title: customization.value?.titles.message?.trim() || props.draft.title }))
const plan = computed(() => customization.value?.meeting)
const fields = computed(() => props.settings.mode === 'invitation' ? choiceFields.filter(field => plan.value?.owners[field.id] !== 'omitted') : [])
const summary = computed(() => meetingAnswers(plan.value, answers.value))
const finalLocation = computed(() => {
  if (plan.value?.owners.place === 'omitted') return null
  return plan.value?.owners.place === 'author' ? plan.value.location ?? null : location.value
})
function fixed(field: ChoiceKey) { return plan.value?.owners[field] === 'author' }
const preferenceOrder: ChoiceKey[][] = [['date', 'time'], ['food'], ['drinks'], ['place'], ['activity']]
const preferenceFields = computed(() => preferenceOrder.map(keys => keys.flatMap(key => fields.value.filter(field => field.id === key && !fixed(key)))).filter(group => group.length))
const preferenceIndex = ref(0)
const preferenceCount = computed(() => Math.max(1, preferenceFields.value.length))
const currentFields = computed(() => preferenceFields.value[preferenceIndex.value] ?? [])
const currentField = computed(() => currentFields.value[0])
const lastPreference = computed(() => preferenceIndex.value >= preferenceCount.value - 1)
const displayValue = (key: ChoiceKey) => key === 'date' ? summary.value.date?.split('-').reverse().join('.') : summary.value[key]
watch(preferenceCount, count => { preferenceIndex.value = Math.min(preferenceIndex.value, count - 1) })
function focusPreference() {
  void nextTick(() => {
    const heading = stageElement.value?.querySelector<HTMLElement>('h2')
    heading?.setAttribute('tabindex', '-1')
    heading?.focus({ preventScroll: true })
    heading?.scrollIntoView({ block: 'nearest', behavior: 'instant' })
  })
}
function previousPreference() {
  if (busy.value || !preferenceIndex.value) return
  preferenceIndex.value--
  focusPreference()
}
function submitPreference() {
  if (busy.value || refreshRequired.value) return
  const field = currentField.value
  if (!plan.value && field?.id === 'place' && !answers.value.place?.trim() && !location.value) return
  if (!lastPreference.value) {
    preferenceIndex.value++
    focusPreference()
    return
  }
  void go('finish')
}
function selectPlace(value: string) {
  if (answers.value.place !== value) location.value = null
  answers.value.place = value
}
const busy = ref(false)
const error = ref('')
const refreshRequired = ref(false)
const retryEvent = ref<FlowEvent | null>(null)
function reloadInvitation() { window.location.reload() }
const declineTaps = ref(0)
async function shrinkDecline() {
  if (busy.value || refreshRequired.value || declineTaps.value >= 3) return
  declineTaps.value++
  if (declineTaps.value === 3) {
    await nextTick()
    stageElement.value?.querySelector<HTMLElement>('.recipient-accept-button')?.focus({ preventScroll: true })
  }
}
async function go(event: FlowEvent) {
  if (busy.value || refreshRequired.value) return
  if (event === 'continue' && step.value === 'extra-page' && pageIndex.value + 1 < pages.value.length) {
    pageIndex.value++
    focusPreference()
    return
  }
  const logicalStep = step.value === 'media' || step.value === 'extra-page' ? 'message' : step.value
  const next: ExperienceStep = step.value === 'message' && event === 'continue' && pages.value.length ? 'extra-page' : (step.value === 'message' || step.value === 'extra-page') && event === 'continue' && mediaLayout.value.separate.length ? 'media' : props.live && props.answered && props.settings.mode === 'invitation' && logicalStep === 'message' && event === 'continue' ? 'finished' : transition(logicalStep, event, props.settings)
  if (next === step.value) return
  if (next === 'extra-page') pageIndex.value = 0
  if (next === 'accepted' && !plan.value && (!summary.value.date || !summary.value.time || (!summary.value.place && !location.value))) return
  busy.value = true; error.value = ''; retryEvent.value = null
  try {
    if (!props.live) {
      focusNext = !!root.value?.contains(document.activeElement)
      stopOpeningTimers()
      step.value = next
      return
    }
    if (event === 'open') await props.openRequest?.()
    if (!props.answered && (next === 'accepted' || next === 'declined' || next === 'finished')) {
      const reply: RecipientReply = { decision: next, answers: next === 'accepted' ? summary.value : {} }
      if (next === 'accepted' && finalLocation.value) reply.location = finalLocation.value
      if (next === 'finished' && gift.value) {
        const choice = customGiftChoice.value.trim() || giftChoice.value
        const note = giftNote.value.trim()
        if (choice || note) reply.gift = { choice, note }
      }
      await props.replyRequest?.(reply)
    }
    step.value = next
  } catch (caught) {
    const err = caught as { statusCode?: number, status?: number, response?: { status?: number } } | null
    const status = err?.statusCode ?? err?.status ?? err?.response?.status ?? 0
    refreshRequired.value = [401, 403, 404, 409, 410, 423].includes(status)
    if (status === 409) error.value = 'Ответ уже сохранён. Обновите открытку, чтобы увидеть актуальное состояние.'
    else if (status === 410) error.value = 'Срок действия приглашения истёк.'
    else if (refreshRequired.value) error.value = 'Доступ к открытке изменился. Обновите страницу.'
    else if (status === 422) error.value = 'Проверьте выбранные данные и повторите попытку.'
    else if (status === 429) error.value = 'Слишком много запросов. Попробуйте позже.'
    else error.value = 'Не удалось сохранить действие. Проверьте подключение и повторите попытку.'
    if (!refreshRequired.value) retryEvent.value = event
  }
  finally { busy.value = false }
}
const flowContent = useTemplateRef<HTMLElement>('flowContent')
const demoStage = useTemplateRef<HTMLElement>('demoStage')
const {
  demoVisible,
  demoRunning,
  demoFading,
  demoOpened,
  demoEffect,
  demoBurst,
  demoOrigin,
  demoHeight,
  cancelOpeningDemo,
  previewOpeningEffect,
} = useOpeningDemo({
  root,
  flowContent,
  demoStage,
  motionPaused,
  isActive: () => props.active,
  canStart: () => !props.live && !busy.value && !envelopeMoving.value,
  clearBurst: () => { burst.value = 0 },
})
const viewingPhase = computed(() => phaseByStep[demoVisible.value ? 'opening' : step.value])
const scratchOpening = computed(() => step.value === 'opening' && opening.value?.mode === 'scratch' && !demoVisible.value)
function reset() {
  cancelOpeningDemo()
  burst.value = 0
  envelopeBurst.value = false
  openingBurst.value = false
  burstEffect.value = 'confetti'
  burstOrigin.value = undefined
  error.value = ''; refreshRequired.value = false; retryEvent.value = null
  focusNext = false
  previewRun.value++
  step.value = 'opening'
  declineTaps.value = 0
  preferenceIndex.value = 0
  pageIndex.value = 0
  answers.value = {}
  location.value = null
  giftChoice.value = ''
  customGiftChoice.value = ''
  giftNote.value = ''
  previewAnswer.value = ''
  previewPinError.value = false
  startOpening()
}
defineExpose({ reset, previewOpeningEffect })
watch([() => opening.value?.mode, () => opening.value?.timing, () => props.settings.mode, () => props.draft.category], () => { if (!props.live) reset() })
watch([() => opening.value?.delay_seconds, () => props.previewOpensAt], () => { if (!props.live && step.value === 'opening' && opening.value?.mode === 'scheduled') startOpening() })
watch(() => props.previewPin, () => { if (!props.live) { previewAnswer.value = ''; previewPinError.value = false } })
</script>

<template>
  <section ref="root" class="recipient-experience" :data-embedded="embedded" :data-theme="draft.theme" :data-scratch="scratchOpening ? 'true' : undefined" aria-label="Сценарий получателя">
    <DecorativeBackground :config="draft.background" />
    <CelebrationBurst :trigger="burst" :envelope="envelopeBurst" :opening="openingBurst" :effect="burstEffect" :origin="burstOrigin" :fountain="step === 'accepted' || step === 'finished'" />
    <MotionToggle v-if="!embedded" />
    <div v-if="live" class="recipient-top">Личное послание</div>
    <div ref="flowContent" class="recipient-flow-content" :data-fading="demoFading" :data-opening-demo="demoRunning" :style="demoHeight === undefined ? undefined : { minHeight: demoHeight + 'px' }">
    <div class="recipient-progress" aria-label="Ход просмотра">
      <div class="recipient-progress-label">
        <span aria-live="polite" aria-atomic="true">Этап {{ viewingPhase + 1 }} из {{ viewingPhases.length }}<span class="sr-only">. {{ viewingPhases[viewingPhase] }}</span></span>
        <button v-if="!live" type="button" class="icon-button recipient-reset" :disabled="busy" aria-label="Начать заново" title="Начать просмотр заново" @click="reset"><RotateCcw :size="18" aria-hidden="true" /></button>
      </div>
      <div class="recipient-progress-track" aria-hidden="true"><span v-for="(phase, index) in viewingPhases" :key="phase" :data-complete="index <= viewingPhase" /></div>
    </div>
    <div v-show="!demoVisible" ref="stageElement" :inert="demoRunning" class="recipient-stage" :data-step="step">
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseButton v-if="refreshRequired" variant="secondary" block @click="reloadInvitation">Обновить открытку</BaseButton>
      <BaseButton v-else-if="retryEvent === 'open' && opening?.mode === 'scratch'" :loading="busy" variant="secondary" block @click="go('open')">Повторить открытие</BaseButton>
      <LocalMediaPreview v-if="stagePhoto" :media="stagePhoto" data-stage-photo />
      <template v-if="step === 'opening'">
        <template v-if="opening?.mode === 'scratch'">
          <h2>{{ title('Сотри фон') }}</h2>
          <ScratchReveal :key="previewRun" :color="opening.scratch_color" :hint="opening.hint" :disabled="busy || refreshRequired" @reveal="go('open')" />
        </template>
        <template v-else-if="!live && opening?.mode === 'scheduled'">
          <h2>{{ title(opening.hint || 'Ещё не время!') }}</h2>
          <p role="timer" class="opening-countdown">{{ timerValid ? countdown : '—:—:—' }}</p>
          <BaseButton :disabled="!timerValid || remaining > 0" @click="go('open')">{{ button('open') }}</BaseButton>
          <button v-if="timerValid && remaining > 0" type="button" class="back-link" @click="go('open')">Пропустить ожидание в предпросмотре</button>
        </template>
        <form v-else-if="!live && opening?.mode === 'pin'" class="recipient-form" @submit.prevent="checkPreviewPin">
          <h2>{{ opening.pin_question || 'Введите код' }}</h2>
          <label class="field">Код из цифр<input v-model="previewAnswer" class="ui-input recipient-pin" inputmode="numeric" :maxlength="opening.pin_digits" autocomplete="off" placeholder="Введите код"></label>
          <BaseNotice v-if="previewPinError" kind="error">Неверный код. Попробуйте ещё раз.</BaseNotice>
          <BaseButton type="submit" :disabled="!previewPin || previewAnswer.length !== opening.pin_digits">{{ button('open') }}</BaseButton>
        </form>
        <template v-else-if="opening?.mode === 'envelope'">
          <div class="opening-envelope" :data-opening="envelopeMoving" aria-hidden="true"><div class="opening-envelope-paper"><Heart :size="30" /></div><svg class="opening-envelope-front" viewBox="0 0 140 78" aria-hidden="true"><path class="opening-envelope-face" d="M0 0 70 34 140 0V64A14 14 0 0 1 126 78H14A14 14 0 0 1 0 64Z"/><path class="opening-envelope-seam" d="M.7 1.1 70 34.8 139.3 1.1V64A13.3 13.3 0 0 1 126 77.3H14A13.3 13.3 0 0 1 .7 64Z"/></svg></div>
          <h2>{{ title('Для тебя кое-что есть') }}</h2><p>{{ opening.hint || 'Небольшое личное послание.' }}</p>
          <BaseButton :disabled="busy || refreshRequired || envelopeMoving" @click="openEnvelope">{{ button('open') }} <ArrowRight :size="17" /></BaseButton>
        </template>
        <template v-else>
          <OccasionMascot v-if="draft.icon !== 'heart'" :kind="mood" audience="her" class="recipient-occasion-art" /><div v-else class="recipient-symbol"><MailOpen :size="54" :stroke-width="1.4" /></div>
          <h2>{{ title('Для тебя кое-что есть') }}</h2><p>Небольшое личное послание.</p>
          <BaseButton :disabled="busy || refreshRequired" @click="go('open')">{{ button('open') }} <ArrowRight :size="17" /></BaseButton>
        </template>
      </template>
      <template v-else-if="step === 'message'">
        <MessageMedia :draft="messageDraft" :items="generalMedia" :layout="customization?.media_layout" :live="live" :active="active && !demoRunning" />
        <BaseButton :disabled="busy || refreshRequired" @click="go('continue')">{{ button('continue') }} <ArrowRight :size="17" /></BaseButton>
      </template>
      <template v-else-if="step === 'extra-page' && currentPage">
        <p class="eyebrow">Страница {{ pageIndex + 2 }} из {{ pages.length + 1 }}</p>
        <h2>{{ currentPage.title || 'Для тебя' }}</h2>
        <p v-if="currentPage.message" class="extra-page-text">{{ currentPage.message }}</p>
        <LocalMediaPreview v-if="pagePhoto" :media="pagePhoto" :active="active && !demoRunning" data-page-photo />
        <BaseButton :disabled="busy || refreshRequired" block @click="go('continue')">{{ button('continue') }} <ArrowRight :size="17" aria-hidden="true" /></BaseButton>
        <BaseButton variant="secondary" :disabled="busy" block @click="pageIndex > 0 ? (pageIndex--, focusPreference()) : step = 'message'">Назад</BaseButton>
      </template>
      <template v-else-if="step === 'media'">
        <h2>Для тебя</h2>
        <LocalMediaPreview v-for="item in mediaLayout.separate" :key="item.url" :media="item" :active="active && !demoRunning" data-media-placement="step" />
        <BaseButton :disabled="busy || refreshRequired" @click="go('continue')">{{ button('continue') }} <ArrowRight :size="17" /></BaseButton>
      </template>
      <template v-else-if="step === 'gift' && gift && giftProfile">
        <div class="recipient-symbol"><Gift :size="48" aria-hidden="true" /></div>
        <h2>{{ title(giftProfile.heading) }}</h2>
        <p v-if="gift.handover" class="gift-detail">Когда ждать подарок: {{ gift.handover }}</p>
        <BaseButton @click="go('reveal')">{{ button('reveal') }} <ArrowRight :size="17" /></BaseButton>
      </template>
      <form v-else-if="step === 'wish' && gift && giftProfile" class="recipient-form" @submit.prevent="go('finish')">
        <h2>{{ title(gift.surprise ? 'Вот что тебя ждёт' : giftProfile.question) }}</h2>
        <p v-if="gift.surprise" class="gift-detail">{{ gift.surprise }}</p>
        <template v-if="!answered">
          <fieldset class="gift-options" :aria-label="gift.surprise ? undefined : giftProfile.question">
            <legend v-if="gift.surprise">{{ giftProfile.question }}</legend>
            <button
              v-for="choice in giftProfile.choices" :key="choice" type="button" class="ui-button ui-button--secondary"
              :aria-pressed="!customGiftChoice.trim() && choice === giftChoice"
              @click="chooseGift(choice)"
            >{{ choice }}</button>
          </fieldset>
          <label class="field">Свой вариант подарка<input v-model="customGiftChoice" class="ui-input" maxlength="120" placeholder="Ваш вариант" @input="giftChoice = ''"></label>
          <label class="field">Ответ автору<textarea v-model="giftNote" class="ui-input" maxlength="240" rows="2" placeholder="Можно написать пожелание или сказать спасибо" /></label>
        </template>
        <BaseButton type="submit" :disabled="busy || refreshRequired">{{ customization?.buttons.finish || (!answered && (giftChoice || customGiftChoice.trim() || giftNote.trim()) ? 'Отправить ответ' : 'Завершить') }}</BaseButton>
      </form>
      <template v-else-if="step === 'decision' && !answered">
        <div class="recipient-symbol"><Heart :size="48" :stroke-width="1.5" /></div>
        <h2>{{ title('Пойдём на свидание?') }}</h2>
        <BaseButton class="recipient-accept-button" :disabled="busy || refreshRequired" @click="go('accept')">{{ declineTaps === 3 ? 'Да' : button('accept') }}</BaseButton>
        <BaseButton v-if="declineTaps < 3" class="recipient-decline-button" :data-decline-taps="declineTaps" :data-motion-paused="motionPaused" :disabled="busy || refreshRequired" variant="secondary" @click="shrinkDecline">{{ buttonLabels.decline }}</BaseButton>
        <span v-else class="recipient-decline-reaction" aria-hidden="true">💋</span>
      </template>
      <form v-else-if="step === 'preferences' && !answered" class="recipient-form" @submit.prevent="submitPreference">
        <h2>{{ preferenceIndex === 0 ? title('Как тебе будет удобно?') : currentField?.label }}</h2>
        <template v-if="preferenceIndex === 0">
          <div v-for="field in fields.filter(item => fixed(item.id))" :key="field.id" class="meeting-fixed">
            <span class="field-label">{{ field.label }} · уже выбрано</span>
            <strong v-if="displayValue(field.id)">{{ displayValue(field.id) }}</strong>
            <LocationLinks v-if="field.id === 'place' && finalLocation" :location="finalLocation" :place="summary.place" />
          </div>
        </template>
        <p v-if="!currentField && !fields.length">Детали встречи можно обсудить позже.</p>
        <div v-if="currentFields.length" :key="currentFields[0]?.id" class="recipient-preference" :data-preference="currentFields[0]?.id">
          <template v-for="field in currentFields" :key="field.id">
          <div v-if="field.type === 'date' || field.type === 'time'" class="recipient-temporal">
            <BaseTemporalPicker v-model="answers[field.id]" :mode="field.type" :label="field.label" :required="!plan" :related-date="field.type === 'time' ? summary.date : undefined" />
            <div v-if="(field.type === 'date' ? plan?.date_options : plan?.time_options)?.length" class="gift-options" role="group" :aria-label="'Варианты: ' + field.label">
              <BaseButton v-for="option in (field.type === 'date' ? plan?.date_options : plan?.time_options)" :key="option" variant="secondary" :aria-pressed="answers[field.id] === option" @click="answers[field.id] = option">{{ option }}</BaseButton>
            </div>
          </div>
          <template v-else-if="field.id === 'place'">
            <MeetingTiles field="place" :options="customization?.options.place" :model-value="answers.place" :legacy="!plan" @update:model-value="selectPlace" />
            <BaseLocationPicker v-model="answers.place" v-model:location="location" :label="field.label" :placeholder="field.placeholder" :required="!plan && !location" />
          </template>
          <MeetingTiles v-else-if="field.id === 'food' || field.id === 'drinks' || field.id === 'activity'" v-model="answers[field.id]" :field="field.id" :options="customization?.options[field.id]" :legacy="!plan" :label="field.label" :placeholder="field.placeholder" />
          </template>
        </div>
        <div class="recipient-preference-actions">
          <BaseButton v-if="preferenceIndex > 0" type="button" variant="secondary" :disabled="busy || refreshRequired" @click="previousPreference">Назад</BaseButton>
          <BaseButton type="submit" :disabled="busy || refreshRequired">{{ lastPreference ? button('finish') : 'Далее' }}</BaseButton>
        </div>
      </form>
      <template v-else-if="step === 'accepted'">
        <div class="recipient-symbol"><Heart :size="48" /></div>
        <h2>{{ plan?.negotiate ? 'Предложение отправлено' : title('До встречи!') }}</h2><p>{{ plan?.negotiate ? 'Дождись подтверждения деталей встречи или предложи изменения.' : 'Вот что получилось выбрать.' }}</p>
        <dl v-if="Object.keys(summary).length" class="recipient-summary">
          <template v-for="field in fields" :key="field.id"><template v-if="summary[field.id]"><dt>{{ field.label }}</dt><dd>{{ displayValue(field.id) }}</dd></template></template>
        </dl>
        <LocationLinks v-if="finalLocation || summary.place" :location="finalLocation" :place="summary.place" />
        <MeetingCalendar v-if="live && !plan?.negotiate && summary.date && summary.time" :details="{ date: summary.date, time: summary.time, place: summary.place ?? '', location: finalLocation ?? null }" :version="0" />
      </template>
      <template v-else-if="step === 'declined'"><h2>{{ title('Спасибо за ответ') }}</h2><p>Любой ответ важен. Это абсолютно нормально.</p></template>
      <template v-else><OccasionMascot v-if="draft.icon !== 'heart'" :kind="mood" audience="her" class="recipient-occasion-art" /><div v-else class="recipient-symbol"><Heart :size="48" /></div><h2>{{ title('Пусть день будет прекрасным!') }}</h2></template>
    </div>
    <div v-if="step !== 'opening' && mediaLayout.audio.length" v-show="!demoVisible" :key="previewRun" class="recipient-music" aria-label="Музыка">
      <LocalMediaPreview v-for="item in mediaLayout.audio" :key="item.url" :media="item" :active="active && !demoRunning" />
    </div>
    <div v-if="demoVisible" ref="demoStage" class="recipient-stage opening-effect-demo" data-step="opening" :data-opened="demoOpened" aria-label="Демонстрация открытия">
      <CelebrationBurst :trigger="demoBurst" opening :effect="demoEffect" :origin="demoOrigin" />
      <div class="opening-envelope" aria-hidden="true"><div class="opening-envelope-paper"><Heart :size="30" /></div><svg class="opening-envelope-front" viewBox="0 0 140 78" aria-hidden="true"><path class="opening-envelope-face" d="M0 0 70 34 140 0V64A14 14 0 0 1 126 78H14A14 14 0 0 1 0 64Z"/><path class="opening-envelope-seam" d="M.7 1.1 70 34.8 139.3 1.1V64A13.3 13.3 0 0 1 126 77.3H14A13.3 13.3 0 0 1 .7 64Z"/></svg></div>
      <h2>{{ customization?.titles.opening?.trim() || 'Для тебя кое-что есть' }}</h2>
      <p>{{ opening?.hint || 'Небольшое личное послание.' }}</p>
      <BaseButton disabled>{{ button('open') }} <ArrowRight :size="17" /></BaseButton>
    </div>
    </div>
  </section>
</template>

<style scoped>
.recipient-experience[data-scratch]{overflow:hidden}
.recipient-experience[data-scratch]:not([data-embedded="true"]){min-height:calc(100dvh - 96px)}
.recipient-experience[data-scratch][data-embedded="true"]{border-radius:0}
.recipient-experience[data-scratch] .recipient-progress,
.recipient-experience[data-scratch] .recipient-stage > :not(.scratch-reveal){position:relative;z-index:2}
.recipient-experience[data-scratch] .recipient-progress{pointer-events:none}
.recipient-experience[data-scratch] .recipient-progress button{pointer-events:auto}
.recipient-experience[data-scratch] .recipient-progress-label{color:#fff;text-shadow:0 1px 4px #0009}
.recipient-experience[data-scratch] .recipient-reset{color:#fff}
.recipient-experience[data-scratch] .recipient-progress-track > span{background:color-mix(in srgb,#fff 38%,transparent)}
.recipient-experience[data-scratch] .recipient-progress-track > span[data-complete=true]{background:#fff}
.recipient-experience[data-scratch] .recipient-stage > h2{color:#fff;text-shadow:0 1px 5px #0009;pointer-events:none}
@media(max-width:480px){.recipient-experience[data-scratch]:not([data-embedded="true"]){min-height:calc(100dvh - 56px)}}
.recipient-decline-button{justify-self:center;inline-size:100%;transition:inline-size .24s ease}
.recipient-decline-button[data-decline-taps="1"]{inline-size:78%}
.recipient-decline-button[data-decline-taps="2"]{inline-size:56%}
.recipient-decline-button[data-motion-paused=true]{transition:none}
.recipient-decline-reaction{justify-self:center;align-self:center;margin-block:8px;font-family:"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif;font-size:1.75rem;line-height:1}
@media(prefers-reduced-motion:reduce){.recipient-decline-button{transition:none}}
.recipient-flow-content{min-width:0;transition:opacity .18s ease}
.recipient-flow-content[data-fading=true]{opacity:0;pointer-events:none}
.opening-effect-demo{position:relative;isolation:isolate;overflow:hidden}
.opening-effect-demo > :not(.ambient-burst){animation:none!important}
.opening-effect-demo .opening-envelope-paper,.opening-effect-demo .opening-envelope-front{transition:opacity .22s ease}
.opening-effect-demo[data-opened=true] .opening-envelope-front{opacity:.35}
@media(prefers-reduced-motion:reduce){.recipient-flow-content,.opening-effect-demo .opening-envelope-paper,.opening-effect-demo .opening-envelope-front{transition:none}}

.recipient-preference { display: grid; gap: 12px; min-width: 0; }
.recipient-temporal { display: grid; gap: 8px; min-width: 0; }
.recipient-temporal + .recipient-temporal { padding-block-start: 12px; border-block-start: 1px solid var(--line); }
.recipient-preference-actions { display: flex; gap: 8px; }
.recipient-preference-actions > button { flex: 1; min-width: 0; }
.recipient-music{display:grid;gap:8px;margin-top:12px;min-width:0}
.gift-detail { white-space: pre-wrap; overflow-wrap: anywhere; }
.gift-options { display: flex; flex-wrap: wrap; gap: .45rem; min-width: 0; padding: 0; border: 0; }
.gift-options legend { margin-bottom: .5rem; font-weight: 700; }
.gift-options button { flex: 1 1 auto; min-width: 0; font-size: .85rem; }
.gift-options button[aria-pressed=true] { background: var(--brand-primary); color: var(--brand-foreground); }
.meeting-fixed{display:grid;gap:4px;text-align:left;padding:9px 0;border-bottom:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 12%,transparent)}.meeting-fixed strong{font-size:.94rem;overflow-wrap:anywhere}
.recipient-occasion-art{width:112px;height:118px;margin:4px auto 10px;pointer-events:none}
.opening-envelope{position:relative;isolation:isolate;width:140px;height:112px;margin:12px auto 0}
.opening-envelope::before{content:"";position:absolute;inset:0 0 26px;z-index:0;border-radius:14px 14px 0 0;background:var(--card-bg,#f3dfe8)}
.opening-envelope-paper{position:absolute;z-index:1;left:19px;right:19px;top:9px;height:82px;display:grid;place-items:center;border-radius:9px;background:white;color:var(--card-ink,#a7466d);transition:translate .36s ease}
.opening-envelope-front{position:absolute;inset:34px 0 0;z-index:2;display:block;width:100%;height:78px;pointer-events:none}
.opening-envelope-face{fill:color-mix(in srgb,var(--card-ink,#a7466d) 28%,white)}
.opening-envelope-seam{fill:none;stroke:color-mix(in srgb,var(--brand-primary) 32%,transparent);stroke-width:1.2;stroke-linejoin:round}
.opening-envelope[data-opening=true] .opening-envelope-paper{translate:0 -52px}
.opening-countdown{font-size:2rem;font-variant-numeric:tabular-nums;font-weight:750}
@media(prefers-reduced-motion:reduce){.opening-envelope-paper{transition:none}}
</style>

<style scoped>
.extra-page-text{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%;text-align:center}
</style>
