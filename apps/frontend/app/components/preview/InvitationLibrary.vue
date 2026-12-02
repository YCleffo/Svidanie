<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import LocationLinks from '~/components/ui/LocationLinks.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import ShareQr from './ShareQr.vue'
import { invitationShare, shareKind, shareText, shareHtml } from '#shared/utils/invitation-share'
import BackgroundEditor from './BackgroundEditor.vue'
import CelebrationBurst from './CelebrationBurst.vue'
import MotionToggle from './MotionToggle.vue'
import { defaultPolicy } from '#shared/types/background'
import AccessEditor from './AccessEditor.vue'
import OpeningEditor from './OpeningEditor.vue'
import AttachmentPicker from './AttachmentPicker.vue'
import { localDateTime, utcDateTime } from '#shared/utils/invitation-access'
import { replyLabels, statusLabels, type Invitation, type InvitationMedia } from '#shared/types/invitations'
import { themeLabels } from '#shared/types/catalog'
import { paymentLabels, paymentAmount, starsPaymentConfig, type StarsConfig, type PaymentConfig, type PaymentOrder, type AddonTariff } from '#shared/types/payments'
import ScenarioEditor from './ScenarioEditor.vue'
import MediaLayoutEditor from './MediaLayoutEditor.vue'
import { persistMediaLayout, type MediaLayout } from '#shared/utils/media-preview'
import MeetingPlanEditor from './MeetingPlanEditor.vue'
import GiftPlanEditor from './GiftPlanEditor.vue'
import { choiceFields, emptyCustomization, giftKinds, normalizeCustomization, openingError, meetingPlanError } from '#shared/utils/recipient-flow'

const telegram = useTelegram()
const sharing = ref(false)
const shareOpen = ref(false)
const shareRow = ref<Invitation | null>(null)
const shareNotice = ref('')
const webapp = () => (window as Window & { Telegram?: { WebApp?: import('~/composables/useTelegram').TelegramWebApp } }).Telegram?.WebApp
const nativeTelegramShare = computed(() => telegram.active.value && !!webapp()?.isVersionAtLeast?.('8.0') && !!webapp()?.shareMessage)
function invitationUrl(row: Invitation) { return origin.value + '/invite/' + row.token }
function kindOf(row: Invitation) {
  const opening = row.content.scenario?.opening
  const protectedCard = row.pin_enabled || !!(row.opens_at && Date.parse(row.opens_at) > now.value) || (!row.opens_at && opening?.mode === 'scheduled')
  return shareKind(row.snapshot.category_id, protectedCard)
}
const shareDesign = computed(() => shareRow.value ? invitationShare[kindOf(shareRow.value)] : null)
function showShare(row: Invitation) {
  if (!row.token || row.status !== 'published' || expired(row)) return
  shareRow.value = row; shareNotice.value = ''; shareOpen.value = true
}
function shareable(row: Invitation) { return !!row.token && row.status === 'published' && !expired(row) }
async function copyMessage(row: Invitation) {
  if (!shareable(row)) return
  const url = invitationUrl(row)
  const kind = kindOf(row)
  try {
    if (navigator.clipboard?.write && typeof ClipboardItem !== 'undefined') {
      try {
        await navigator.clipboard.write([new ClipboardItem({
          'text/plain': new Blob([shareText(kind, url)], { type: 'text/plain' }),
          'text/html': new Blob([shareHtml(kind, url)], { type: 'text/html' }),
        })])
        shareNotice.value = 'Сообщение скопировано. В приложениях с форматированием ссылка будет внутри текста.'
        return
      } catch { /* fall back to plain text */ }
    }
    await navigator.clipboard.writeText(shareText(kind, url))
    shareNotice.value = 'Сообщение со ссылкой скопировано.'
  } catch { shareNotice.value = 'Не удалось скопировать. Выделите готовый текст вручную.' }
}
async function shareNative(row: Invitation) {
  if (!shareable(row)) return
  const copy = invitationShare[kindOf(row)]
  try {
    if (navigator.share) await navigator.share({ text: copy.lead + '\n\n' + copy.cta, url: invitationUrl(row) })
    else await copyMessage(row)
  } catch (err) {
    if ((err as Error).name !== 'AbortError') await copyMessage(row)
  }
}
async function shareTelegram(row: Invitation, format: 'link' | 'qr' = 'link') {
  if (!shareable(row) || sharing.value) return
  const sdk = webapp()
  const copy = invitationShare[kindOf(row)]
  const fallback = 'https://t.me/share/url?' + new URLSearchParams({ url: invitationUrl(row), text: copy.lead + '\n\n' + copy.cta + ':' })
  sharing.value = true
  try {
    if (nativeTelegramShare.value && sdk?.shareMessage) {
      const prepared = await $fetch<{ id: string }>('/api/invitations/' + row.id + '/telegram-share', { method: 'POST', query: { format } })
      sdk.shareMessage(prepared.id)
      return
    }
    if (format === 'qr') { error.value = 'Скачайте PNG и отправьте его как фото.'; return }
    if (telegram.active.value && sdk?.openTelegramLink) sdk.openTelegramLink(fallback)
    else window.location.assign(fallback)
  } catch {
    if (format === 'qr') error.value = 'Не удалось подготовить QR в Telegram. Скачайте PNG и отправьте его как фото.'
    else if (telegram.active.value && sdk?.openTelegramLink) sdk.openTelegramLink(fallback)
    else window.location.assign(fallback)
  } finally { sharing.value = false }
}
const rows = ref<Invitation[]>([])
const paymentConfig = ref<PaymentConfig | null>(null)
const telegramPaymentBlocked = computed(() => telegram.active.value && (telegram.status.value !== 'authenticated' || (paymentConfig.value?.mode !== 'mock' && (paymentConfig.value?.mode !== 'telegram_stars' || !webapp()?.openInvoice))))
const orders = ref<PaymentOrder[]>([])
const checkoutDialog = ref(false)
const checkoutRow = ref<Invitation | null>(null)
const checkoutAddon = ref<AddonTariff | null>(null)
function addonOrders(row: Invitation) { return orders.value.filter(o => o.invitation_id === row.id && o.product !== "publication" && ["creating", "pending", "review"].includes(o.status)) }
function activeOrder(id: string) { return orders.value.find(order => order.invitation_id === id && order.product === 'publication' && order.status !== 'canceled') }
async function loadPayments() {
  const base = await $fetch<PaymentConfig>('/api/payments/config')
  paymentConfig.value = telegram.active.value && base.mode !== 'mock' ? starsPaymentConfig(await $fetch<StarsConfig>('/api/payments/stars/config')) : base
  orders.value = await $fetch('/api/payments/orders')
}
const media = ref<InvitationMedia[]>([])
const editing = ref<Invitation | null>(null)
const selectedMedia = ref<string[]>([])
const custom = ref(emptyCustomization())
const editorMedia = computed(() => {
  const libraryIds = new Set(media.value.map(asset => asset.id))
  return [...media.value, ...(editing.value?.attachments ?? []).filter(asset => !libraryIds.has(asset.id))]
})
const selectedAssets = computed(() => selectedMedia.value.flatMap(id => {
  const asset = editorMedia.value.find(item => item.id === id)
  return asset ? [asset] : []
}))
const mediaLayout = computed<MediaLayout>({ get: () => custom.value.media_layout ?? {}, set: value => { custom.value.media_layout = value } })
const layoutItems = computed(() => selectedAssets.value
  .filter(item => !Object.values(custom.value.photos).includes(item.id))
  .map(({ id, kind }) => ({ id, kind, name: (kind === 'image' ? 'Фото ' : kind === 'video' ? 'Видео ' : 'Аудио ') + id.slice(0, 8), url: '/api/media/' + id + '/content' })))
const availableGiftKind = computed(() => editing.value?.content.mode === 'greeting' ? giftKinds.get(editing.value.snapshot.category_id) : undefined)
function addGift() {
  if (availableGiftKind.value) custom.value.gift = { kind: availableGiftKind.value, surprise: '', handover: '' }
}
const imageChoices = computed(() => selectedAssets.value
  .filter(item => item.kind === 'image')
  .map(({ id }) => ({ id, label: 'Фото ' + id.slice(0, 8) })))
const opensAt = ref('')
const pin = ref('')
const removePin = ref(false)
const busy = ref(false)
const error = ref('')
const success = ref('')
const burst = ref(0)
const confirm = ref<{ row: Invitation, operation: 'revoke' | 'delete' } | null>(null)
const dialog = ref(false)
const origin = ref('')
const now = ref(Date.now())
let clock: ReturnType<typeof setInterval> | undefined
function expired(row: Invitation) { return !!row.expires_at && new Date(row.expires_at).getTime() <= now.value }
onBeforeUnmount(() => { if (clock) clearInterval(clock) })
const { branding } = useBranding()
async function load() { rows.value = await $fetch<Invitation[]>('/api/invitations') }
onMounted(async () => {
  origin.value = window.location.origin
  clock = setInterval(() => { now.value = Date.now() }, 1000)
  try { await load(); await loadPayments(); media.value = await $fetch<InvitationMedia[]>('/api/media') }
  catch { error.value = 'Не удалось загрузить открытки.' }
})
function edit(row: Invitation) {
  editing.value = { ...row, content: { ...row.content, background: { ...row.content.background } } }
  selectedMedia.value = row.attachments.map(item => item.id)
  custom.value = JSON.parse(JSON.stringify(row.content.scenario ?? emptyCustomization()))
  opensAt.value = localDateTime(row.opens_at); pin.value = ''; removePin.value = false
}
async function perform(fn: () => Promise<void>, message: string) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { const published = new Set(rows.value.filter(row => row.status === 'published').map(row => row.id)); await fn(); await load(); await loadPayments(); success.value = message; if (rows.value.some(row => row.status === 'published' && !published.has(row.id))) burst.value++ }
  catch { error.value = 'Не удалось выполнить действие. Обновите список и проверьте данные.' }
  finally { busy.value = false }
}
async function save() {
  const row = editing.value
  if (!row) return
  const planIssue = row.content.mode === 'invitation' ? meetingPlanError(custom.value.meeting) : ''; if (planIssue) { error.value = planIssue; return }
  if (custom.value.opening) {
    const issue = openingError(custom.value.opening, opensAt.value, pin.value, row.pin_enabled)
    if (issue && !(custom.value.opening.mode === 'scheduled' && custom.value.opening.timing === 'absolute' && opensAt.value === localDateTime(row.opens_at))) { error.value = issue; return }
  }
  if (!custom.value.opening && !removePin.value && pin.value && !/^[0-9]{6}$/.test(pin.value)) { error.value = 'PIN-код должен содержать 6 цифр.'; return }
  await perform(async () => {
    await $fetch('/api/invitations/' + row.id, { method: 'PUT', body: { revision: row.revision, content: { recipient: row.content.recipient, message: row.content.message, theme: row.content.theme, background: row.content.background, scenario: normalizeCustomization({ ...custom.value, media_layout: persistMediaLayout(mediaLayout.value, layoutItems.value.filter(item => item.kind !== 'audio').map(item => item.id)) }, imageChoices.value.map(item => item.id)) }, media_ids: selectedMedia.value, opens_at: custom.value.opening && (custom.value.opening.mode !== 'scheduled' || custom.value.opening.timing !== 'absolute') ? null : utcDateTime(opensAt.value), ...(custom.value.opening ? (custom.value.opening.mode === 'pin' && pin.value ? { opening_pin: pin.value } : {}) : removePin.value ? { pin: null } : pin.value ? { pin: pin.value } : {}) } })
    pin.value = ''; editing.value = null
  }, row.status === 'published' ? 'Правка сохранена.' : 'Черновик сохранён.')
}
function publish(row: Invitation) {
  if (telegramPaymentBlocked.value) return
  checkoutAddon.value = null; checkoutRow.value = row; checkoutDialog.value = true
}
function buyAddon(row: Invitation, addon: AddonTariff) {
  if (telegramPaymentBlocked.value) return
  checkoutRow.value = row; checkoutAddon.value = addon; checkoutDialog.value = true
}
async function startPayment() {
  const row = checkoutRow.value, config = paymentConfig.value
  const addon = checkoutAddon.value
  if (telegramPaymentBlocked.value || !row || !config || (addon ? config.mode === "disabled" || !addon.enabled : !config.available)) return
  await perform(async () => {
    await $fetch('/api/payments/checkout', { method: 'POST', body: { invitation_id: row.id, revision: row.revision, tariff_revision: addon?.revision ?? config.tariff.revision, currency: config.mode === 'telegram_stars' ? 'XTR' : 'RUB', product: addon?.product ?? "publication" } })
    checkoutDialog.value = false
  }, 'Заказ создан.')
}
function openStarsInvoice(order: PaymentOrder) {
  const sdk = webapp()
  if (!telegram.active.value || !sdk?.openInvoice || !order.confirmation_url || busy.value) {
    error.value = 'Откройте Loventra в актуальной версии Telegram.'
    return
  }
  try {
    sdk.openInvoice(order.confirmation_url, status => {
      if (status === 'paid' || status === 'pending') void refreshPayment(order)
      else if (status === 'failed') error.value = 'Telegram не подтвердил оплату. Проверьте статус заказа.'
    })
  } catch { error.value = 'Не удалось открыть счёт Telegram.' }
}
async function refreshPayment(order: PaymentOrder) {
  await perform(async () => { await $fetch('/api/payments/orders/' + order.id + '/refresh', { method: 'POST' }) }, 'Статус оплаты проверен.')
}
async function simulatePayment(order: PaymentOrder, outcome: 'succeeded' | 'canceled') {
  await perform(async () => { await $fetch('/api/payments/orders/' + order.id + '/mock', { method: 'POST', body: { outcome } }) }, outcome === 'succeeded' ? (order.product === 'publication' ? 'Открытка опубликована.' : 'Дополнительная услуга оплачена.') : 'Тестовый платёж отменён.')
}
function ask(row: Invitation, operation: 'revoke' | 'delete') { confirm.value = { row, operation }; dialog.value = true }
async function execute() {
  const action = confirm.value
  if (!action) return
  await perform(async () => {
    const path = '/api/invitations/' + action.row.id
    if (action.operation === 'revoke') await $fetch(path + '/revoke', { method: 'POST', body: { revision: action.row.revision } })
    else await $fetch(path, { method: 'DELETE', body: { revision: action.row.revision } })
    dialog.value = false; editing.value = null
  }, action.operation === 'revoke' ? 'Ссылка отключена.' : 'Открытка удалена.')
}
async function copy(row: Invitation) {
  try { await navigator.clipboard.writeText(origin.value + '/invite/' + row.token); success.value = 'Ссылка скопирована.' }
  catch { error.value = 'Не удалось скопировать. Выберите ссылку вручную.' }
}
</script>
<template>
  <section class="editor-panel editor-content ambient-burst-host">
        <BaseDialog v-model="shareOpen" title="Поделиться приглашением">
      <template v-if="shareRow && shareDesign && shareable(shareRow)">
        <div class="share-social-preview">
          <img :src="'/og/' + shareDesign.image + '.png'" :alt="shareDesign.title" width="1200" height="630">
          <div><small>Loventra</small><strong>{{ shareDesign.title }}</strong><p>{{ shareDesign.description }}</p></div>
        </div>
        <div class="share-message-preview">
          <p>{{ shareDesign.lead }}</p>
          <a :href="invitationUrl(shareRow)" target="_blank" rel="noopener noreferrer">{{ shareDesign.cta }}</a>
        </div>
        <p class="share-note">В Telegram Mini App ссылка будет спрятана в словах. В остальных приложениях формат зависит от мессенджера.</p>
        <BaseNotice v-if="shareNotice" kind="info">{{ shareNotice }}</BaseNotice>
        <div class="share-actions">
          <BaseButton :disabled="sharing" @click="shareTelegram(shareRow)">Отправить в Telegram</BaseButton>
          <BaseButton variant="secondary" @click="shareNative(shareRow)">Поделиться</BaseButton>
          <BaseButton variant="secondary" @click="copyMessage(shareRow)">Копировать красивый текст</BaseButton>
          <BaseButton variant="ghost" @click="copy(shareRow); shareNotice = success || error">Копировать ссылку</BaseButton>
        </div>
        <label class="field">Текст для ручной отправки<textarea class="ui-input" readonly rows="4" :value="shareText(kindOf(shareRow), invitationUrl(shareRow))" /></label>
      </template>
      <p v-else>Приглашение недоступно для отправки.</p>
    </BaseDialog>
    <CelebrationBurst :trigger="burst" fountain />
    <h2>Мои открытки</h2>
    <MotionToggle />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="!rows.length">Открыток пока нет.</p>
    <article v-for="row in rows" :key="row.id" class="editor-content invitation-record">
      <strong>{{ row.content.recipient || row.snapshot.template.title }}</strong><small>{{ row.status === 'published' && expired(row) ? 'Срок действия истёк' : statusLabels[row.status] }} · {{ row.snapshot.category_label }} · v{{ row.template_version }}</small>
      <p v-if="row.attachments?.length">Медиафайлов: {{ row.attachments.length }}</p>
      <p v-if="row.expires_at">Ссылка действует до {{ new Date(row.expires_at).toLocaleString() }}</p>
      <p v-if="row.pin_enabled">Защищено PIN-кодом.</p><p v-if="row.opens_at">Открытие: {{ new Date(row.opens_at).toLocaleString() }}</p>
      <p v-if="row.opened_at">Получатель открыл открытку.</p>
      <template v-if="row.response">
        <p>Ответ: {{ row.response.gift ? 'Получено пожелание' : replyLabels[row.response.decision] }}</p>
        <dl v-if="Object.keys(row.response.answers).length || row.response.gift" class="recipient-summary">
          <template v-for="field in choiceFields" :key="field.id"><template v-if="row.response.answers[field.id]"><dt>{{ field.label }}</dt><dd>{{ row.response.answers[field.id] }}</dd></template></template>
          <template v-if="row.response.gift?.choice"><dt>Идея для подарка</dt><dd>{{ row.response.gift.choice }}</dd></template>
          <template v-if="row.response.gift?.note"><dt>Пожелание</dt><dd>{{ row.response.gift.note }}</dd></template>
        </dl>
        <LocationLinks v-if="row.response.location || row.response.answers.place" :location="row.response.location" :place="row.response.answers.place" />
      </template>
            <template v-if="row.status === 'draft'">
        <template v-if="!activeOrder(row.id)">
          <BaseButton variant="secondary" :disabled="busy" @click="edit(row)">Редактировать открытку</BaseButton>
          <BaseButton :disabled="telegramPaymentBlocked || busy || editing?.id === row.id || !paymentConfig?.available" @click="publish(row)">Оплатить публикацию<span v-if="paymentConfig && !telegramPaymentBlocked"> · {{ paymentAmount(paymentConfig.tariff.amount_minor, paymentConfig.mode) }}</span></BaseButton>
          <p v-if="telegramPaymentBlocked">Оплата Telegram Stars пока недоступна.</p><p v-else-if="paymentConfig && !paymentConfig.available">Оплата пока недоступна.</p>
        </template>
        <template v-else>
          <template v-for="order in orders.filter(item => item.invitation_id === row.id && item.status !== 'canceled')" :key="order.id">
            <p>{{ paymentLabels[order.status] }} · {{ paymentAmount(order.amount_minor, order.mode) }}</p>
            <BaseButton v-if="order.confirmation_url && order.mode === 'telegram_stars' && telegram.active.value" :disabled="busy" @click="openStarsInvoice(order)">Оплатить Stars</BaseButton><a v-else-if="order.confirmation_url && order.mode !== 'telegram_stars' && (!telegram.active.value || order.mode === 'mock')" :href="order.confirmation_url" class="ui-button ui-button--primary" rel="noreferrer">Перейти к оплате</a>
            <BaseButton v-if="['creating','pending'].includes(order.status)" :disabled="busy" @click="refreshPayment(order)">Проверить оплату</BaseButton>
            <template v-if="paymentConfig?.mode === 'mock' && order.mode === 'mock' && order.status === 'pending'">
              <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
              <BaseButton :disabled="busy" @click="simulatePayment(order, 'succeeded')">Подтвердить тестовую оплату</BaseButton>
              <BaseButton variant="secondary" :disabled="busy" @click="simulatePayment(order, 'canceled')">Отменить тестовую оплату</BaseButton>
            </template>
          </template>
        </template>
      </template>
      <template v-if="row.status === 'published'">
        <p>Доступно правок: {{ row.edit_credits }}</p>
        <BaseButton v-if="row.edit_credits > 0 && !expired(row)" variant="secondary" :disabled="busy || row.pending_payment" @click="edit(row)">Редактировать опубликованную открытку</BaseButton>
        <p v-if="telegramPaymentBlocked || paymentConfig?.mode === 'disabled'">Дополнительные услуги пока недоступны.</p>
        <div v-else-if="paymentConfig && !row.pending_payment" class="flex flex-wrap gap-2">
          <BaseButton v-for="addon in paymentConfig.addons.filter(a => a.enabled && (a.extension_days > 0 || !expired(row)))" :key="addon.product" variant="secondary" :disabled="busy || editing?.id === row.id" @click="buyAddon(row, addon)">{{ addon.label }} · {{ paymentAmount(addon.amount_minor, paymentConfig.mode) }}</BaseButton>
        </div>
        <template v-for="order in addonOrders(row)" :key="order.id">
          <p>{{ order.label }} · {{ paymentLabels[order.status] }} · {{ paymentAmount(order.amount_minor, order.mode) }}</p>
          <BaseButton v-if="order.confirmation_url && order.mode === 'telegram_stars' && telegram.active.value" :disabled="busy" @click="openStarsInvoice(order)">Оплатить Stars</BaseButton><a v-else-if="order.confirmation_url && order.mode !== 'telegram_stars' && (!telegram.active.value || order.mode === 'mock')" :href="order.confirmation_url" class="ui-button ui-button--primary" rel="noreferrer">Перейти к оплате</a>
          <BaseButton v-if="['creating','pending'].includes(order.status)" :disabled="busy" @click="refreshPayment(order)">Проверить оплату</BaseButton>
          <template v-if="paymentConfig?.mode === 'mock' && order.mode === 'mock' && order.status === 'pending'">
            <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
            <BaseButton :disabled="busy" @click="simulatePayment(order, 'succeeded')">Подтвердить тестовую оплату</BaseButton>
            <BaseButton variant="secondary" :disabled="busy" @click="simulatePayment(order, 'canceled')">Отменить тестовую оплату</BaseButton>
          </template>
        </template>
      </template>
      <template v-if="row.status === 'published' && row.token"><template v-if="!expired(row)"><p>Скопируйте ссылку и отправьте её получателю в своей переписке.</p><NuxtLink :to="'/invite/' + row.token" class="back-link" target="_blank" rel="noopener noreferrer">Открыть ссылку</NuxtLink><input class="ui-input" aria-label="Ссылка на открытку" :value="origin + '/invite/' + row.token" readonly><BaseButton @click="copy(row)">Копировать ссылку</BaseButton><BaseButton variant="secondary" :disabled="sharing" @click="showShare(row)">Поделиться приглашением</BaseButton><ShareQr v-if="origin" :url="invitationUrl(row)" :telegram-share="nativeTelegramShare" :sharing="sharing" @telegram="shareTelegram(row, 'qr')" /></template><BaseButton variant="secondary" :disabled="busy || row.pending_payment" @click="ask(row, 'revoke')">Отключить ссылку</BaseButton></template>
      <BaseButton v-else variant="secondary" :disabled="busy || (row.status === 'draft' && !!activeOrder(row.id))" @click="ask(row, 'delete')">Удалить открытку</BaseButton>
      <form v-if="editing?.id === row.id" class="editor-content" @submit.prevent="save">
        <p v-if="row.status === 'published'">При успешном сохранении будет использована одна оплаченная правка.</p>
        <label class="field">Имя получателя<input v-model="editing.content.recipient" class="ui-input" maxlength="40"></label>
        <label class="field">Послание<textarea v-model="editing.content.message" class="ui-input" maxlength="240" /></label>
        <label class="field">Тема<select v-model="editing.content.theme" class="ui-input"><option v-for="theme in editing.snapshot.template.themes" :key="theme" :value="theme">{{ themeLabels[theme] }}</option></select></label>
        <p v-if="editing.content.mode === 'invitation'">Дату, время, место и другие детали выбирает получатель.</p>
        <BackgroundEditor v-model="editing.content.background" :policy="editing.snapshot.template.background ?? defaultPolicy()" />
        <OpeningEditor v-if="custom.opening" v-model="custom.opening" v-model:opens-at="opensAt" v-model:pin="pin" :existing-pin="editing.pin_enabled" />
          <AccessEditor v-else v-model:opens-at="opensAt" v-model:pin="pin" v-model:remove-pin="removePin" :existing-pin="editing.pin_enabled" />
        <AttachmentPicker v-if="branding.mediaEnabled || editing.attachments.length" v-model="selectedMedia" :assets="editorMedia" :disabled="busy" />
        <MediaLayoutEditor v-model="mediaLayout" :items="layoutItems" :disabled="busy" />
        <MeetingPlanEditor v-if="editing.content.mode === 'invitation'" v-model="custom" :disabled="busy" />
        <GiftPlanEditor v-else-if="custom.gift" v-model="custom.gift" :disabled="busy" />
        <BaseButton v-else-if="availableGiftKind && !editing.response" variant="secondary" :disabled="busy" @click="addGift">Добавить сюрприз</BaseButton>
        <ScenarioEditor v-model="custom" :mode="editing.content.mode" :images="imageChoices" :disabled="busy" />
        <BaseButton type="submit" :disabled="busy">Сохранить изменения</BaseButton><BaseButton variant="secondary" @click="editing = null">Отмена</BaseButton>
      </form>
    </article>
    <section v-if="orders.length" class="editor-content"><h3>История платежей</h3><p v-for="order in orders" :key="order.id">{{ order.label }} · {{ paymentAmount(order.amount_minor, order.mode) }} · {{ paymentLabels[order.status] }} · {{ order.mode }}</p></section>
    <BaseDialog v-model="checkoutDialog" title="Подтвердите заказ"><p v-if="paymentConfig">{{ (checkoutAddon ?? paymentConfig.tariff).label }} · {{ paymentAmount((checkoutAddon ?? paymentConfig.tariff).amount_minor, paymentConfig.mode) }}</p><p v-if="checkoutAddon">Правок: {{ checkoutAddon.edit_credits }}. <template v-if="checkoutAddon.extension_days">Продление на {{ checkoutAddon.extension_days }} дней с конца текущего срока или с момента оплаты, если срок истёк.</template></p><p v-else>После подтверждения оплаты ссылка будет действовать {{ paymentConfig?.validity_days ?? 30 }} дней.</p><p class="demo-note"><NuxtLink to="/offer" target="_blank" rel="noopener">Условия публикации и возврата</NuxtLink> · <NuxtLink to="/privacy" target="_blank" rel="noopener">Конфиденциальность</NuxtLink></p><BaseButton :disabled="busy" @click="startPayment">Создать заказ</BaseButton><BaseButton variant="secondary" @click="checkoutDialog = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="dialog" title="Подтвердите действие"><p>{{ confirm?.operation === 'revoke' ? 'Получатель больше не сможет открыть ссылку.' : 'Открытка и её ответ будут удалены.' }}</p><BaseButton :disabled="busy" @click="execute">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </section>
</template>
<style scoped>
.share-social-preview{border:1px solid var(--line,#e6dce1);border-radius:16px;overflow:hidden;background:#fff;color:#352630}.share-social-preview img{width:100%;height:auto;display:block}.share-social-preview>div{padding:12px;display:grid;gap:5px}.share-social-preview small{color:#a8295e;font-size:.75rem}.share-social-preview strong{font-weight:800}.share-social-preview p,.share-note{font-size:.85rem;color:#756570}.share-message-preview{padding:14px;border-radius:14px;background:#faeff3;display:grid;gap:8px}.share-message-preview a{color:#a8295e;text-decoration:underline;font-weight:750}.share-actions{display:flex;flex-wrap:wrap;gap:8px}
</style>
