<script setup lang="ts">
import { ArrowLeft, ArrowRight, Check } from '@lucide/vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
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
import AccessEditor from '~/components/preview/AccessEditor.vue'
import AttachmentPicker from '~/components/preview/AttachmentPicker.vue'
import { utcDateTime } from '#shared/utils/invitation-access'
import RecipientExperience from '~/components/preview/RecipientExperience.vue'
import { animationLabels, themeLabels } from '#shared/types/catalog'

const { categories, draft, scenario, matching, selected, selectCategory, selectTemplate, error: catalogError } = await useCatalog()
const { branding } = useBranding()
const recipientPreview = ref(false)
function showRecipient() { recipientPreview.value = true; nextTick(() => document.getElementById("recipient-preview")?.scrollIntoView({ block: "start" })) }
const { media, error, select, clear } = useLocalMedia()
const authenticated = ref(false)
const assets = ref<InvitationMedia[]>([])
const assetIds = ref<string[]>([])
const pending = shallowRef<{ file: File, kind: MediaKind, preview: LocalMedia | null }[]>([])
const mediaError = ref('')
const previews = computed<LocalMedia[]>(() => [
  ...assetIds.value.flatMap(id => {
    const asset = assets.value.find(item => item.id === id)
    return asset ? [{ url: '/api/media/' + id + '/content', kind: asset.kind, name: id.slice(0, 8) }] : []
  }),
  ...pending.value.flatMap(item => item.preview ? [item.preview] : []),
])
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
const removePin = ref(false)
onMounted(async () => {
  try {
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
  pending.value = [...pending.value, { file, kind, preview: heic ? null : { url: URL.createObjectURL(file), kind, name: file.name } }]
}
function clearPicked() { clear() }
async function saveInvitation() {
  if (!authenticated.value || saving.value || saved.value) return
  if (pin.value && !/^[0-9]{6}$/.test(pin.value)) { saveError.value = 'PIN-код должен содержать 6 цифр.'; return }
  saving.value = true; saveError.value = ''
  try {
    while (pending.value.length && branding.value.mediaEnabled) {
      const item = pending.value[0]!
      const asset = await $fetch<InvitationMedia>('/api/media/' + item.kind, { method: 'POST', body: item.file, headers: { 'Content-Type': 'application/octet-stream' } })
      assets.value = [asset, ...assets.value]
      assetIds.value = [...assetIds.value, asset.id]
      removePending(0)
    }
    saved.value = await $fetch<Invitation>('/api/invitations', { method: 'POST', body: { template_id: draft.templateId, template_version: draft.version, content: { recipient: draft.recipient, message: draft.message, theme: draft.theme, background: draft.background }, media_ids: branding.value.mediaEnabled ? assetIds.value : [], opens_at: utcDateTime(opensAt.value), pin: pin.value || null } })
    pin.value = ''
  } catch { saveError.value = 'Не удалось сохранить открытку. Проверьте авторизацию, шаблон и файл.' }
  finally { saving.value = false }
}
const steps = ['Оформление', 'Послание', 'Предпросмотр'] as const
const step = ref(0)
function next() { if (step.value < steps.length - 1) step.value++ }
function previous() { if (step.value > 0) step.value--; recipientPreview.value = false }
</script>

<template>
  <div class="ambient-page">
    <DecorativeBackground :config="draft.background" page />
    <SiteHeader />
  <main class="site-shell constructor-shell">
    <NuxtLink to="/" class="back-link"><ArrowLeft :size="17" aria-hidden="true" /> На главную</NuxtLink>
    <div class="section-heading"><p class="eyebrow">Конструктор</p><h1>Создайте послание</h1><p>Настройте оформление и текст, затем сохраните открытку в личном кабинете.</p></div>
    <ol class="step-list" aria-label="Этапы">
      <li v-for="(label, index) in steps" :key="label" :aria-current="step === index ? 'step' : undefined" :class="{ active: step === index, complete: step > index }">
        <span><Check v-if="step > index" :size="14" aria-hidden="true" /><template v-else>{{ index + 1 }}</template></span>{{ label }}
      </li>
    </ol>
    <p v-if="catalogError || !selected" role="status">Каталог временно недоступен или пуст.</p><div v-else class="constructor-grid">
      <section class="editor-panel" aria-label="Настройки открытки">
        <div v-if="step === 0" class="editor-content">
          <h2>Выберите повод</h2>
          <div class="option-list">
            <button v-for="item in categories" :key="item.id" type="button" class="option-button" :aria-pressed="draft.category === item.id" @click="selectCategory(item.id)">{{ item.label }}<Check v-if="draft.category === item.id" :size="17" aria-hidden="true" /></button>
          </div>
                    <template v-if="matching.length > 1">
            <h2>Шаблон</h2>
            <div class="template-style-grid">
              <button v-for="item in matching" :key="item.id" type="button" class="template-style" :aria-pressed="draft.templateId === item.id" @click="selectTemplate(item.id)">
                <span class="template-style-art" :data-theme="item.content.default_theme" aria-hidden="true"><span class="template-style-paper" /><span class="template-style-envelope" /></span>
                <strong>{{ item.content.label }}</strong>
                <small>{{ animationLabels[item.content.animation] }}</small>
                <Check v-if="draft.templateId === item.id" class="template-style-check" :size="17" aria-hidden="true" />
              </button>
            </div>
          </template>
          <h2>Цветовая тема</h2>
          <div class="theme-list">
            <button v-for="theme in selected?.content.themes ?? []" :key="theme" type="button" class="theme-button" :data-theme="theme" :aria-pressed="draft.theme === theme" @click="draft.theme = theme"><span class="theme-swatch" />{{ themeLabels[theme] }}</button>
          </div>
          <BackgroundEditor v-model="draft.background" :policy="selected?.content.background ?? defaultPolicy()" />
          <MotionToggle />
        </div>
        <div v-else-if="step === 1" class="editor-content">
          <h2>Ваши слова</h2>
          <BaseField v-model="draft.recipient" label="Имя получателя" placeholder="Например, Саша" :max-length="40" />
          <BaseField v-model="draft.message" label="Послание" placeholder="Напишите что-нибудь тёплое…" multiline :max-length="240" />
          <MediaPicker v-if="branding.mediaEnabled" :media="media" :allow-heic="authenticated" :error="mediaError || error" @select="pick" @clear="clearPicked" />
          <div v-if="authenticated && branding.mediaEnabled" class="editor-content">
            <p>Файлы для открытки: {{ assetIds.length + pending.length }}/5</p>
            <div v-for="(item, index) in pending" :key="index" class="media-selected"><span>{{ item.file.name }}</span><button type="button" :aria-label="'Удалить ' + item.file.name" :disabled="saving || !!saved" @click="removePending(index)">Удалить</button></div>
            <AttachmentPicker v-model="assetIds" :assets="assets" :max="5 - pending.length" :disabled="saving || !!saved" />
          </div>
        </div>
        <div v-else class="editor-content">
          <h2>Как получатель увидит ваше послание</h2>
          <p v-if="scenario.mode === 'invitation'">После согласия получатель сам выберет дату, время, место, еду и занятие. Вам не нужно планировать встречу заранее.</p>
          <p v-else>Получатель откроет ваше поздравление и сможет посмотреть все вложения.</p>
          <BaseButton @click="showRecipient">Посмотреть глазами получателя</BaseButton>
                    <template v-if="authenticated && !saved">
            <AccessEditor v-model:opens-at="opensAt" v-model:pin="pin" v-model:remove-pin="removePin" />
            <BaseNotice v-if="saveError" kind="error">{{ saveError }}</BaseNotice>
            <BaseButton :disabled="saving" @click="saveInvitation">Сохранить открытку</BaseButton>
          </template>
          <template v-else-if="saved"><BaseNotice kind="success">Открытка сохранена.</BaseNotice><NuxtLink to="/account" class="ui-button ui-button--primary">Перейти к открыткам</NuxtLink></template>
          <template v-else><p class="demo-note">Предпросмотр не сохраняется. Для публикации войдите через Telegram.</p><NuxtLink to="/account" class="back-link">Войти для сохранения</NuxtLink></template>
        </div>
        <div class="editor-actions">
          <BaseButton variant="secondary" :disabled="step === 0" @click="previous"><ArrowLeft :size="17" aria-hidden="true" /> Назад</BaseButton>
          <BaseButton v-if="step < steps.length - 1" @click="next">Далее <ArrowRight :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton v-else @click="step = 0; recipientPreview = false">К оформлению</BaseButton>
        </div>
      </section>
      <aside class="preview-panel" aria-label="Предпросмотр"><p class="eyebrow">Так выглядит открытка</p><InvitationCard :draft="draft" /><LocalMediaPreview v-if="branding.mediaEnabled && media" :media="media" /><LocalMediaPreview v-for="item in branding.mediaEnabled ? previews : []" :key="item.url" :media="item" /></aside>
    </div>
  <div v-if="recipientPreview" id="recipient-preview" class="recipient-wrap"><RecipientExperience :draft="draft" :settings="scenario" :media="branding.mediaEnabled ? media : null" :attachments="branding.mediaEnabled ? previews : []" /><BaseButton variant="secondary" @click="recipientPreview = false">Вернуться к редактированию</BaseButton></div>
  </main>
  </div>
</template>
