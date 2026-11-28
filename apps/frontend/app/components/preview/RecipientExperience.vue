<script setup lang="ts">
import { Heart, MailOpen, RotateCcw, ArrowRight } from '@lucide/vue'
import DecorativeBackground from './DecorativeBackground.vue'
import CelebrationBurst from './CelebrationBurst.vue'
import MotionToggle from './MotionToggle.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { RecipientReply } from '#shared/types/invitations'
import BaseButton from '~/components/ui/BaseButton.vue'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import LocalMediaPreview from '~/components/preview/LocalMediaPreview.vue'
import type { PreviewDraft } from '#shared/utils/invitation-preview'
import type { LocalMedia } from '#shared/utils/media-preview'
import { choiceFields, collectAnswers, transition, type FlowEvent, type RecipientAnswer, type RecipientStep, type ScenarioSettings } from '#shared/utils/recipient-flow'

const props = defineProps<{ draft: PreviewDraft, settings: ScenarioSettings, media: LocalMedia | null, attachments?: LocalMedia[], live?: boolean, answered?: boolean, openRequest?: () => Promise<void>, replyRequest?: (reply: RecipientReply) => Promise<void> }>()
const step = ref<RecipientStep>('opening')
const burst = ref(0)
watch(step, value => { if (['message', 'accepted', 'finished'].includes(value) && !props.answered) burst.value++ })
const stageElement = useTemplateRef<HTMLElement>('stageElement')
const progressSteps = computed<RecipientStep[]>(() => {
  if (props.settings.mode === 'greeting' || props.answered) return ['opening', 'message', 'finished']
  return ['opening', 'message', 'decision', 'preferences', 'accepted']
})
const progress = computed(() => {
  if (['accepted', 'declined', 'finished'].includes(step.value)) return progressSteps.value.length
  return Math.max(1, progressSteps.value.indexOf(step.value) + 1)
})
watch(step, async () => {
  await nextTick()
  const heading = stageElement.value?.querySelector<HTMLElement>('h2')
  if (heading) {
    heading.setAttribute('tabindex', '-1')
    heading.focus({ preventScroll: true })
  }
})
const answers = ref<RecipientAnswer>({})
const fields = computed(() => props.settings.mode === 'invitation' ? choiceFields : [])
const summary = computed(() => collectAnswers(fields.value.map(field => field.id), answers.value))
const busy = ref(false)
const error = ref('')
async function go(event: FlowEvent) {
  if (busy.value) return
  const next = props.live && props.answered && step.value === 'message' && event === 'continue' ? 'finished' : transition(step.value, event, props.settings)
  if (next === step.value) return
  if (!props.live) { step.value = next; return }
  busy.value = true; error.value = ''
  try {
    if (event === 'open') await props.openRequest?.()
    if (next === 'accepted' || next === 'declined' || next === 'finished') {
      if (!props.answered) await props.replyRequest?.({ decision: next, answers: next === 'accepted' ? summary.value : {} })
    }
    step.value = next
  } catch { error.value = 'Не удалось сохранить действие. Повторите попытку.' }
  finally { busy.value = false }
}
function reset() {
  step.value = 'opening'
  answers.value = {}
}
</script>

<template>
  <section class="recipient-experience" :data-theme="draft.theme" aria-label="Сценарий получателя">
    <DecorativeBackground :config="draft.background" />
    <CelebrationBurst :trigger="burst" :fountain="step === 'accepted' || step === 'finished'" />
    <MotionToggle />
    <div class="recipient-top"><span>{{ live ? 'Личное послание' : 'Предпросмотр получателя' }}</span><button v-if="!live" type="button" class="icon-button" aria-label="Начать заново" @click="reset"><RotateCcw :size="18" /></button></div>
    <div class="recipient-progress" aria-label="Ход просмотра"><div class="recipient-progress-label" aria-live="polite"><span>Этап {{ progress }} из {{ progressSteps.length }}</span></div><div class="recipient-progress-track" aria-hidden="true"><span v-for="index in progressSteps.length" :key="index" :data-complete="index <= progress" /></div></div>
    <div ref="stageElement" class="recipient-stage" :data-step="step"><BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <template v-if="step === 'opening'">
        <div class="recipient-symbol"><MailOpen :size="54" :stroke-width="1.4" /></div>
        <h2>Для тебя кое-что есть</h2><p>Небольшое личное послание.</p>
        <BaseButton :disabled="busy" @click="go('open')">Открыть <ArrowRight :size="17" /></BaseButton>
      </template>
      <template v-else-if="step === 'message'">
        <InvitationCard :draft="draft" :live="live" />
        <LocalMediaPreview v-if="media" :media="media" />
        <LocalMediaPreview v-for="item in attachments ?? []" :key="item.url" :media="item" />
        <BaseButton :disabled="busy" @click="go('continue')">Продолжить <ArrowRight :size="17" /></BaseButton>
      </template>
      <template v-else-if="step === 'decision' && !answered">
        <div class="recipient-symbol"><Heart :size="48" :stroke-width="1.5" /></div>
        <h2>Пойдём на свидание?</h2><p>Выбирай то, что действительно хочется.</p>
        <BaseButton :disabled="busy" @click="go('accept')">Да, с удовольствием</BaseButton>
        <BaseButton :disabled="busy" variant="secondary" @click="go('decline')">Нет, спасибо</BaseButton>
      </template>
      <form v-else-if="step === 'preferences' && !answered" class="recipient-form" @submit.prevent="go('finish')">
        <h2>Как тебе будет удобно?</h2><p>Все поля необязательны.</p>
        <label v-for="field in fields" :key="field.id" class="field">
          <span class="field-label">{{ field.label }}</span>
          <input v-model="answers[field.id]" class="ui-input" :type="field.type" :placeholder="field.placeholder" :maxlength="field.type === 'text' ? 120 : undefined">
        </label>
        <BaseButton type="submit" :disabled="busy">Готово</BaseButton>
      </form>
      <template v-else-if="step === 'accepted'">
        <div class="recipient-symbol"><Heart :size="48" /></div>
        <h2>До встречи!</h2><p>Вот что получилось выбрать.</p>
        <dl v-if="Object.keys(summary).length" class="recipient-summary">
          <template v-for="field in fields" :key="field.id"><template v-if="summary[field.id]"><dt>{{ field.label }}</dt><dd>{{ summary[field.id] }}</dd></template></template>
        </dl>
      </template>
      <template v-else-if="step === 'declined'"><h2>Спасибо за ответ</h2><p>Любой ответ важен. Это абсолютно нормально.</p></template>
      <template v-else><div class="recipient-symbol"><Heart :size="48" /></div><h2>Пусть день будет прекрасным!</h2></template>
      <p v-if="!live && ['accepted', 'declined', 'finished'].includes(step)" class="demo-note">Демонстрация: ответ никуда не отправлен.</p>
    </div>
  </section>
</template>
