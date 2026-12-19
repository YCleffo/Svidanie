<script setup lang="ts">
import { Copy } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import LocationLinks from '~/components/ui/LocationLinks.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import { sendPreparedTelegramMessage, type TelegramWebApp } from '~/composables/useTelegram'
import ShareQr from './ShareQr.vue'
import ScheduledDelivery from './ScheduledDelivery.vue'
import MeetingAgreementPanel from './MeetingAgreementPanel.vue'
import MeetingCalendar from './MeetingCalendar.vue'
import { invitationShare, shareKind, shareText, shareHtml } from '#shared/utils/invitation-share'
import BackgroundEditor from './BackgroundEditor.vue'
import CelebrationBurst from './CelebrationBurst.vue'
import { defaultPolicy } from '#shared/types/background'
import AccessEditor from './AccessEditor.vue'
import OpeningEditor from './OpeningEditor.vue'
import AttachmentPicker from './AttachmentPicker.vue'
import { localDateTime, utcDateTime } from '#shared/utils/invitation-access'
import { replyLabels, statusLabels, type Invitation, type InvitationMedia } from '#shared/types/invitations'
import { themeLabels } from '#shared/types/catalog'
import BaseField from '~/components/ui/BaseField.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import GiftCertificatesPanel from './GiftCertificatesPanel.vue'
import CheckoutSummary from '~/components/payment/CheckoutSummary.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import { paymentLabels, paymentAmount, starsPaymentConfig, type PublicationTier, type PromoQuote, type StarsConfig, type PaymentConfig, type PaymentOrder, type AddonTariff } from '#shared/types/payments'
import { paymentContactProblem } from '#shared/utils/payment-contact'
import { hasPaymentVisit, markPaymentVisit } from '#shared/utils/payment-visit'
import PaymentContactField from '~/components/payment/PaymentContactField.vue'
import ScenarioEditor from './ScenarioEditor.vue'
import MediaLayoutEditor from './MediaLayoutEditor.vue'
import { persistMediaLayout, type MediaLayout } from '#shared/utils/media-preview'
import MeetingPlanEditor from './MeetingPlanEditor.vue'
import ExtraPagesEditor from './ExtraPagesEditor.vue'
import GiftPlanEditor from './GiftPlanEditor.vue'
import { choiceFields, emptyCustomization, giftKinds, normalizeCustomization, openingError, meetingPlanError, keepPagePhotos, messageAttachments } from '#shared/utils/recipient-flow'

const props = defineProps<{ telegramLinked: boolean, highlightOrder?: string | null, view?: 'cards' | 'purchases' }>()
const { displayName } = useBranding()
const telegram = useTelegram()
const sharing = ref(false)
const shareOpen = ref(false)
const shareRow = ref<Invitation | null>(null)
const shareNotice = ref('')
const shareMessage = ref('')
const shareBotUrl = ref('')
type ShareNoticeKind = 'info' | 'error' | 'success'
const shareNoticeKind = ref<ShareNoticeKind>('info')
let shareRequest: AbortController | undefined
const webapp = () => (window as Window & { Telegram?: { WebApp?: TelegramWebApp } }).Telegram?.WebApp
const nativeTelegramShare = computed(() => props.telegramLinked && telegram.active.value && !!webapp()?.isVersionAtLeast?.('8.0') && !!webapp()?.shareMessage)
function invitationUrl(row: Invitation) { return origin.value + '/invite/' + row.token }
function kindOf(row: Invitation) {
  const opening = row.content.scenario?.opening
  const protectedCard = row.pin_enabled || !!(row.opens_at && Date.parse(row.opens_at) > now.value) || (!row.opens_at && opening?.mode === 'scheduled')
  return shareKind(row.snapshot.category_id, protectedCard)
}
const shareDesign = computed(() => shareRow.value ? invitationShare[kindOf(shareRow.value)] : null)
function showShare(row: Invitation) {
  if (!row.token || row.status !== 'published' || expired(row)) return
  shareRow.value = row; shareNotice.value = ''; shareBotUrl.value = ''; shareNoticeKind.value = 'info'
  shareMessage.value = invitationShare[kindOf(row)].lead
  shareOpen.value = true
}
function shareable(row: Invitation) { return !!row.token && row.status === 'published' && !expired(row) }
async function copyMessage(row: Invitation) {
  if (!shareable(row)) return
  const url = invitationUrl(row)
  const kind = kindOf(row)
  shareNoticeKind.value = 'info'
  try {
    if (navigator.clipboard?.write && typeof ClipboardItem !== 'undefined') {
      try {
        await navigator.clipboard.write([new ClipboardItem({
          'text/plain': new Blob([shareText(kind, url, shareMessage.value, displayName.value)], { type: 'text/plain' }),
          'text/html': new Blob([shareHtml(kind, url, shareMessage.value, displayName.value)], { type: 'text/html' }),
        })])
        shareNotice.value = 'Сообщение скопировано. В приложениях с форматированием ссылка будет внутри текста.'
        return
      } catch { /* fall back to plain text */ }
    }
    await navigator.clipboard.writeText(shareText(kind, url, shareMessage.value, displayName.value))
    shareNotice.value = 'Сообщение со ссылкой скопировано.'
  } catch { shareNotice.value = 'Не удалось скопировать. Выделите готовый текст вручную.' }
}
async function shareNative(row: Invitation) {
  if (!shareable(row)) return
  try {
    if (navigator.share) await navigator.share({ text: shareMessage.value.trim(), url: invitationUrl(row) })
    else await copyMessage(row)
  } catch (err) {
    if ((err as Error).name !== 'AbortError') await copyMessage(row)
  }
}
async function shareTelegram(row: Invitation, format: 'link' | 'qr' = 'link') {
  if (!props.telegramLinked || !shareable(row) || sharing.value) return
  const sdk = webapp()
  const controller = new AbortController()
  shareRequest = controller
  sharing.value = true
  if (format === 'link') { shareNotice.value = ''; shareBotUrl.value = '' }
  const path = '/api/invitations/' + row.id + '/telegram-share'
  const options = { method: 'POST', retry: 0, timeout: 15_000, signal: controller.signal } as const
  const alternative = format === 'qr' ? 'Скачайте PNG и отправьте его как фото.' : 'Повторите попытку или скопируйте текст.'
  function feedback(text: string, kind: ShareNoticeKind) {
    if (format === 'link') { shareNotice.value = text; shareNoticeKind.value = kind }
    return { text, kind }
  }
  try {
    if (nativeTelegramShare.value && sdk?.shareMessage) {
      const prepared = await $fetch<{ id: string }>(path, { ...options, query: { format }, body: format === 'link' ? { text: shareMessage.value } : undefined })
      const status = await sendPreparedTelegramMessage(sdk, prepared.id, controller.signal)
      if (controller.signal.aborted || status === 'cancelled') return
      if (status === 'sent') return feedback(format === 'qr' ? 'QR-код отправлен в Telegram.' : 'Приглашение отправлено в Telegram.', 'success')
      if (status === 'unconfirmed') return feedback('Telegram не подтвердил отправку. Проверьте выбранный чат перед повторной попыткой.', 'info')
      if (status === 'expired') return feedback('Срок действия подготовленного сообщения истёк. ' + alternative, 'error')
      return feedback('Telegram не смог отправить сообщение. ' + alternative, 'error')
    }
    if (format === 'qr') return feedback(alternative, 'info')
    const result = await $fetch<{ bot_url: string }>(path + '/chat', { ...options, body: { text: shareMessage.value } })
    if (controller.signal.aborted) return
    shareBotUrl.value = result.bot_url
    return feedback('Сообщение отправлено в ваш чат с ботом. Откройте его и перешлите получателю.', 'info')
  } catch {
    if (controller.signal.aborted) return
    if (format === 'qr') return feedback('Не удалось подготовить QR в Telegram. ' + alternative, 'error')
    return feedback('Не удалось отправить сообщение. Проверьте доступность бота или скопируйте текст.', 'error')
  } finally {
    shareRequest = undefined
    sharing.value = false
  }
}
const rows = ref<Invitation[]>([])
const paymentConfig = ref<PaymentConfig | null>(null)
const telegramPaymentBlocked = computed(() => telegram.active.value && (telegram.status.value !== 'authenticated' || (paymentConfig.value?.mode !== 'mock' && (paymentConfig.value?.mode !== 'telegram_stars' || !webapp()?.openInvoice))))
const orders = ref<PaymentOrder[]>([])
const orderOffset = ref(0)
const orderLimit = ref(15)
const orderedHistory = computed(() => [...orders.value].sort((a, b) => b.created_at.localeCompare(a.created_at)))
const visibleOrders = computed(() => orderedHistory.value.slice(orderOffset.value, orderOffset.value + orderLimit.value))
watch(() => orders.value.length, total => {
  orderOffset.value = Math.min(orderOffset.value, Math.max(0, Math.ceil(total / orderLimit.value) - 1) * orderLimit.value)
})
const invoiceOpen = ref(false)
const paymentSyncing = ref(false)
const paymentNotice = ref('')
const ordersVerified = ref(false)
const checkoutUnconfirmed = ref(false)
const paymentLocked = computed(() => busy.value || invoiceOpen.value || paymentSyncing.value || !ordersVerified.value || checkoutUnconfirmed.value)
let invoiceGeneration = 0
let invoiceTimer: ReturnType<typeof setTimeout> | undefined
let paymentTimer: ReturnType<typeof setTimeout> | undefined
let paymentDisposed = false
const paymentPending = computed(() => orders.value.some(order => ['creating', 'pending', 'review'].includes(order.status)))
const paymentRequest = { retry: 0, timeout: 15000 } as const
function clearInvoiceTimer() {
  if (invoiceTimer) clearTimeout(invoiceTimer)
  invoiceTimer = undefined
}
function schedulePaymentSync(delay = 800) {
  if (paymentDisposed || paymentTimer) return
  paymentTimer = setTimeout(() => {
    paymentTimer = undefined
    if (document.hidden) return
    if (busy.value || paymentSyncing.value) { schedulePaymentSync(1000); return }
    void syncPaymentState()
  }, delay)
}
async function syncPaymentState() {
  if (paymentDisposed || paymentSyncing.value || busy.value) return
  paymentSyncing.value = true
  try {
    await loadPayments()
    if (paymentDisposed) return
    await load()
    if (checkoutUnconfirmed.value) {
      checkoutUnconfirmed.value = false
      checkoutDialog.value = false
    }
    if (!paymentPending.value && !invoiceOpen.value && paymentConfig.value) paymentNotice.value = ''
  } catch {
    if (!paymentDisposed) paymentNotice.value = 'Не удалось проверить актуальный статус оплаты. Повторите проверку позже.'
  } finally { paymentSyncing.value = false }
}
function resumePayments() {
  if (!document.hidden && (paymentPending.value || invoiceOpen.value || checkoutUnconfirmed.value || !ordersVerified.value)) schedulePaymentSync()
}
const checkoutDialog = ref(false)
const checkoutRow = ref<Invitation | null>(null)
const checkoutAddon = ref<AddonTariff | null>(null)
const publicationTier = ref<PublicationTier>('standard')
const publicationAvailable = computed(() => !!(paymentConfig.value?.available || paymentConfig.value?.premium_available))
const publicationOptions = computed<{ value: PublicationTier, label: string }[]>(() => {
  const options: { value: PublicationTier, label: string }[] = []
  if (paymentConfig.value?.available) options.push({ value: 'standard', label: 'Стандарт' })
  if (paymentConfig.value?.premium_available) options.push({ value: 'premium', label: 'Premium' })
  return options
})
const publicationPrice = computed(() => publicationTier.value === 'premium' ? paymentConfig.value?.premium : paymentConfig.value?.tariff)
const checkoutPrice = computed(() => checkoutAddon.value ?? publicationPrice.value)
const selectedPublicationAvailable = computed(() => publicationTier.value === 'premium' ? !!paymentConfig.value?.premium_available : !!paymentConfig.value?.available)
function selectPublicationTier(value: PublicationTier) { if (promoBusy.value) return; publicationTier.value = value; resetPromo() }
const redeemTarget = ref<Invitation | null>(null)
const redeemOpen = ref(false)
const giftCode = ref('')
const giftError = ref('')
function showRedeem(row: Invitation) { redeemTarget.value = row; giftCode.value = ''; giftError.value = ''; redeemOpen.value = true }
watch(redeemOpen, value => { if (!value) { giftCode.value = ''; redeemTarget.value = null; giftError.value = '' } })
async function redeemGift() {
  const row = redeemTarget.value
  if (!row || busy.value || !/^[A-Za-z0-9_-]{43}$/.test(giftCode.value.trim())) return
  busy.value = true; giftError.value = ''; error.value = ''; success.value = ''
  try {
    await $fetch('/api/payments/gifts/redeem', { ...paymentRequest, method: 'POST', body: { code: giftCode.value.trim(), invitation_id: row.id, revision: row.revision } })
    redeemOpen.value = false
    await loadPayments(); await load()
    success.value = 'Сертификат активирован. Открытка опубликована.'
  } catch { giftError.value = 'Не удалось подтвердить активацию. Проверь код и состояние черновика.' }
  finally { busy.value = false }
}
async function refreshGifts() { await loadPayments(); await load() }
const promoInput = ref('')
const promoQuote = ref<PromoQuote | null>(null)
const promoBusy = ref(false)
const promoError = ref('')
const normalizedPromo = computed(() => promoInput.value.trim().toUpperCase())
const promoValid = computed(() => !normalizedPromo.value || promoQuote.value?.code === normalizedPromo.value)
function resetPromo() { promoInput.value = ''; promoQuote.value = null; promoError.value = '' }
watch(() => [checkoutRow.value?.id, checkoutAddon.value?.product, publicationTier.value, publicationPrice.value?.revision, paymentConfig.value?.mode], resetPromo)
watch(normalizedPromo, () => { promoQuote.value = null; promoError.value = '' })
watch(() => props.highlightOrder, async id => {
  if (!id) return
  await nextTick()
  document.querySelector(`[data-invitation-id="${id}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
})
async function applyPromo() {
  const row = checkoutRow.value, config = paymentConfig.value, code = normalizedPromo.value
  const tier = publicationTier.value, price = publicationPrice.value
  if (!row || !config || !price || !selectedPublicationAvailable.value || checkoutAddon.value || promoBusy.value || !/^[A-Z0-9][A-Z0-9_-]{2,31}$/.test(code)) return
  promoBusy.value = true; promoError.value = ''; promoQuote.value = null
  try {
    const result = await $fetch<PromoQuote>('/api/payments/quote', { ...paymentRequest, method: 'POST', body: { invitation_id: row.id, revision: row.revision, tariff_revision: price.revision, publication_tier: tier, currency: config.mode === 'telegram_stars' ? 'XTR' : 'RUB', promo_code: code } })
    if (checkoutDialog.value && checkoutRow.value?.id === row.id && normalizedPromo.value === code && publicationTier.value === tier && publicationPrice.value?.revision === price.revision && paymentConfig.value?.mode === config.mode) promoQuote.value = result
  } catch { promoError.value = 'Промокод недоступен. Проверьте код или попробуйте без скидки.' }
  finally { promoBusy.value = false }
}
function addonOrders(row: Invitation) { return orders.value.filter(o => o.invitation_id === row.id && o.product !== "publication" && ["creating", "pending", "review"].includes(o.status)) }
function activeOrder(id: string) { return orders.value.find(order => order.invitation_id === id && order.product === 'publication' && order.status !== 'canceled') }
async function loadPayments() {
  ordersVerified.value = false
  try {
    orders.value = await $fetch<PaymentOrder[]>('/api/payments/orders', paymentRequest)
    ordersVerified.value = true
  } catch (caught) {
    paymentConfig.value = null
    throw caught
  }
  // Existing orders remain visible even if the price/config endpoint is down.
  try {
    const base = await $fetch<PaymentConfig>('/api/payments/config', paymentRequest)
    paymentConfig.value = telegram.active.value && base.mode !== 'mock' ? starsPaymentConfig(await $fetch<StarsConfig>('/api/payments/stars/config', paymentRequest)) : base
  } catch {
    paymentConfig.value = null
    paymentNotice.value = 'Тарифы временно недоступны. Существующие заказы можно проверить.'
  }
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
const layoutItems = computed(() => messageAttachments(selectedAssets.value, custom.value)
  .map(({ id, kind }) => ({ id, kind, name: (kind === 'image' ? 'Фото ' : kind === 'video' ? 'Видео ' : 'Аудио ') + id.slice(0, 8), url: '/api/media/' + id + '/content' })))
function setSelectedMedia(ids: string[]) {
  const next = persistMediaLayout(mediaLayout.value, ids)
  for (const id of ids) {
    if (!selectedMedia.value.includes(id) && editorMedia.value.some(item => item.id === id && item.kind === 'audio')) next[id] = 'below'
  }
  custom.value.pages = keepPagePhotos(custom.value.pages, ids)
  mediaLayout.value = next
  selectedMedia.value = ids
}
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
const checkoutContact = ref('')
const checkoutContactError = ref('')
const burst = ref(0)
const confirm = ref<{ row: Invitation, operation: 'revoke' | 'delete' } | null>(null)
const dialog = ref(false)
const origin = ref('')
const now = ref(Date.now())
let clock: ReturnType<typeof setInterval> | undefined
function expired(row: Invitation) { return !!row.expires_at && new Date(row.expires_at).getTime() <= now.value }
onBeforeUnmount(() => {
  shareRequest?.abort()
  paymentDisposed = true
  invoiceGeneration++
  clearInvoiceTimer()
  if (paymentTimer) clearTimeout(paymentTimer)
  if (clock) clearInterval(clock)
  document.removeEventListener('visibilitychange', resumePayments)
  window.removeEventListener('focus', resumePayments)
  webapp()?.offEvent?.('activated', resumePayments)
})
const { branding } = useBranding()
async function load() { rows.value = await $fetch<Invitation[]>('/api/invitations', paymentRequest) }
onMounted(async () => {
  origin.value = window.location.origin
  document.addEventListener('visibilitychange', resumePayments)
  window.addEventListener('focus', resumePayments)
  if (telegram.active.value && webapp()?.isVersionAtLeast?.('8.0')) webapp()?.onEvent?.('activated', resumePayments)
  clock = setInterval(() => { now.value = Date.now() }, 1000)
  try { await load(); await loadPayments(); media.value = await $fetch<InvitationMedia[]>('/api/media', paymentRequest) }
  catch { error.value = 'Не удалось загрузить открытки.' }
})
function edit(row: Invitation) {
  editing.value = { ...row, content: { ...row.content, background: { ...row.content.background } } }
  selectedMedia.value = row.attachments.map(item => item.id)
  custom.value = JSON.parse(JSON.stringify(row.content.scenario ?? emptyCustomization()))
  opensAt.value = localDateTime(row.opens_at); pin.value = ''; removePin.value = false
}
async function perform(fn: () => Promise<void>, message: string) {
  if (busy.value || paymentSyncing.value || invoiceOpen.value) return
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
    await $fetch('/api/invitations/' + row.id, { method: 'PUT', body: { revision: row.revision, content: { recipient: row.content.recipient, message: row.content.message, theme: row.content.theme, background: row.content.background, scenario: normalizeCustomization({ ...custom.value, media_layout: persistMediaLayout(mediaLayout.value, layoutItems.value.map(item => item.id)) }, imageChoices.value.map(item => item.id)) }, media_ids: selectedMedia.value, opens_at: custom.value.opening && (custom.value.opening.mode !== 'scheduled' || custom.value.opening.timing !== 'absolute') ? null : utcDateTime(opensAt.value), ...(custom.value.opening ? (custom.value.opening.mode === 'pin' && pin.value ? { opening_pin: pin.value } : {}) : removePin.value ? { pin: null } : pin.value ? { pin: pin.value } : {}) } })
    pin.value = ''; editing.value = null
  }, row.status === 'published' ? 'Правка сохранена.' : 'Черновик сохранён.')
}
function publish(row: Invitation) {
  if (telegramPaymentBlocked.value || paymentLocked.value) return
  resetPromo(); publicationTier.value = paymentConfig.value?.available ? 'standard' : 'premium'; checkoutAddon.value = null; checkoutRow.value = row; checkoutDialog.value = true
}
function buyAddon(row: Invitation, addon: AddonTariff) {
  if (telegramPaymentBlocked.value || paymentLocked.value) return
  resetPromo(); publicationTier.value = 'standard'; checkoutRow.value = row; checkoutAddon.value = addon; checkoutDialog.value = true
}
async function startPayment() {
  const row = checkoutRow.value, config = paymentConfig.value
  const addon = checkoutAddon.value
  const price = addon ?? publicationPrice.value
  if (!price || promoBusy.value || (!addon && !promoValid.value) || paymentLocked.value || telegramPaymentBlocked.value || !row || !config || (addon ? config.mode === "disabled" || !addon.enabled : !selectedPublicationAvailable.value)) return
  checkoutContactError.value = ''
  if (config.mode === 'yookassa_live') {
    const problem = paymentContactProblem(checkoutContact.value)
    checkoutContactError.value = problem
    if (problem) return
  }
  busy.value = true; error.value = ''; success.value = ''
  checkoutDialog.value = false
  let created: PaymentOrder | null = null
  try {
    created = await $fetch<PaymentOrder>('/api/payments/checkout', { ...paymentRequest, method: 'POST', body: { invitation_id: row.id, revision: row.revision, tariff_revision: price.revision, publication_tier: addon ? 'standard' : publicationTier.value, currency: config.mode === 'telegram_stars' ? 'XTR' : 'RUB', product: addon?.product ?? "publication", customer_contact: checkoutContact.value.trim() || null, ...(!addon && promoQuote.value ? { promo_code: promoQuote.value.code, expected_amount_minor: promoQuote.value.amount_minor } : {}) } })
    await loadPayments()
    await load()
    success.value = 'Заказ создан.'
  } catch {
    checkoutUnconfirmed.value = true
    paymentNotice.value = 'Не удалось подтвердить создание заказа. Сначала обновите заказы; не оплачивайте повторно.'
    schedulePaymentSync()
  } finally { busy.value = false }
  if (!created) return
  const current = orders.value.find(item => item.id === created.id) ?? created
  if (current.status !== 'pending' || !current.confirmation_url) return
  if (current.mode === 'telegram_stars' && telegram.active.value) {
    if (paymentLocked.value) schedulePaymentSync()
    else openStarsInvoice(current)
    return
  }
  if (current.mode !== 'telegram_stars' && current.mode !== 'mock') window.location.assign(current.confirmation_url)
}
function openStarsInvoice(order: PaymentOrder) {
  const sdk = webapp()
  if (paymentLocked.value) return
  if (!telegram.active.value || !sdk?.openInvoice || !order.confirmation_url) {
    error.value = 'Откройте Lovrenta в актуальной версии Telegram.'
    return
  }
  if (!['creating', 'pending'].includes(order.status)) return
  const generation = ++invoiceGeneration
  invoiceOpen.value = true
  error.value = ''; success.value = ''; paymentNotice.value = ''
  // A native callback may never arrive after suspension. Unlock only after a bounded wait;
  // the existing order remains the sole source of truth.
  invoiceTimer = setTimeout(() => {
    if (paymentDisposed || generation !== invoiceGeneration) return
    invoiceOpen.value = false
    invoiceGeneration++
    paymentNotice.value = 'Telegram не вернул статус счёта. Проверьте текущий заказ перед повторной оплатой.'
    schedulePaymentSync()
  }, 90000)
  try {
    sdk.openInvoice(order.confirmation_url, status => {
      if (paymentDisposed || generation !== invoiceGeneration) return
      invoiceGeneration++
      clearInvoiceTimer()
      invoiceOpen.value = false
      paymentNotice.value = status === 'cancelled' ? 'Окно оплаты закрыто. Заказ сохранён; можно проверить его статус.'
        : status === 'failed' ? 'Telegram не подтвердил оплату. Проверьте статус заказа.'
        : 'Ожидаем подтверждение оплаты от сервера.'
      // Do not open or create any new order from a client callback.
      if (paymentSyncing.value || busy.value) schedulePaymentSync()
      else void refreshPayment(order)
    })
  } catch {
    invoiceGeneration++
    clearInvoiceTimer()
    invoiceOpen.value = false
    error.value = 'Не удалось открыть счёт Telegram. Проверьте статус существующего заказа.'
    schedulePaymentSync()
  }
}
async function refreshPayment(order: PaymentOrder) {
  if (!['creating', 'pending', 'review'].includes(order.status)) return
  await perform(async () => { await $fetch('/api/payments/orders/' + order.id + '/refresh', { ...paymentRequest, method: 'POST' }) }, 'Статус оплаты проверен.')
}
async function simulatePayment(order: PaymentOrder, outcome: 'succeeded' | 'canceled') {
  await perform(async () => { await $fetch('/api/payments/orders/' + order.id + '/mock', { ...paymentRequest, method: 'POST', body: { outcome } }) }, outcome === 'succeeded' ? (order.product === 'publication' ? 'Открытка опубликована.' : 'Дополнительная услуга оплачена.') : 'Тестовый платёж отменён.')
}
const duplicateKeys = new Map<string, string>()
const duplicateTarget = ref<Invitation | null>(null)
const duplicateDialog = ref(false)
async function duplicateInvitation() {
  const row = duplicateTarget.value
  if (!row || busy.value || paymentSyncing.value || invoiceOpen.value) return
  const storageKey = 'loventra:duplicate-request:' + row.id
  let remembered: string | null = null
  try { remembered = sessionStorage.getItem(storageKey) } catch { /* optional storage */ }
  const key = duplicateKeys.get(row.id) ?? (remembered && /^[0-9a-f-]{36}$/i.test(remembered) ? remembered : crypto.randomUUID())
  duplicateKeys.set(row.id, key)
  try { sessionStorage.setItem(storageKey, key) } catch { /* optional storage */ }
  busy.value = true; error.value = ''; success.value = ''
  try {
    const created = await $fetch<Invitation>('/api/invitations/' + row.id + '/duplicate', {
      ...paymentRequest, method: 'POST', headers: { 'Idempotency-Key': key },
    })
    duplicateKeys.delete(row.id)
    try { sessionStorage.removeItem(storageKey) } catch { /* optional storage */ }
    duplicateDialog.value = false; duplicateTarget.value = null
    rows.value = [created, ...rows.value.filter(item => item.id !== created.id)]
    success.value = 'Копия сохранена как новый черновик.'
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    error.value = status === 409 ? 'Не удалось создать копию: проверьте лимит открыток.'
      : 'Не удалось подтвердить создание копии. Повторите запрос — дубликат не появится.'
  } finally { busy.value = false }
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
        <BaseDialog v-model="shareOpen" title="Поделиться приглашением" size="wide" class="share-dialog">
      <template v-if="shareRow && shareDesign && shareable(shareRow)">
        <div class="share-layout">
          <div class="share-compose">
            <label class="field"><span class="field-label">Текст сообщения</span><textarea v-model="shareMessage" class="ui-input" rows="4" maxlength="1000" placeholder="Напишите своё послание" /></label>
            <small class="share-count">{{ shareMessage.length }}/1000</small>
            <p v-if="telegramLinked" class="share-note">В Telegram ссылка будет скрыта в названии сайта.</p>
            <div class="share-actions">
              <BaseButton v-if="telegramLinked" :loading="sharing" block @click="shareTelegram(shareRow)">{{ nativeTelegramShare ? 'Отправить в Telegram' : 'Получить в Telegram' }}</BaseButton>
              <a v-if="shareBotUrl" :href="shareBotUrl" target="_blank" rel="noopener noreferrer" class="ui-button ui-button--secondary ui-button--block">Открыть бота</a>
              <BaseButton variant="secondary" @click="copyMessage(shareRow)">Копировать текст</BaseButton>
              <BaseButton variant="secondary" @click="shareNative(shareRow)">Поделиться</BaseButton>
              <BaseButton variant="ghost" block @click="copy(shareRow); shareNotice = success || error; shareNoticeKind = error ? 'error' : 'info'">Копировать ссылку</BaseButton>
            </div>
            <BaseNotice v-if="shareNotice" :kind="shareNoticeKind">{{ shareNotice }}</BaseNotice>
            <p class="share-note">При копировании или отправке в другие приложения формат зависит от мессенджера.</p>
          </div>
          <div class="share-preview">
            <span class="field-label">Предпросмотр сообщения</span>
            <div class="share-message-preview">
              <p v-if="shareMessage.trim()">{{ shareMessage.trim() }}</p>
              <a :href="invitationUrl(shareRow)" target="_blank" rel="noopener noreferrer">{{ displayName }}</a>
            </div>
            <div class="share-social-preview">
          <img :src="'/og/' + shareDesign.image + '.png'" :alt="shareDesign.title" width="1200" height="630">
          <div><small>{{ displayName }}</small><strong>{{ shareDesign.title }}</strong><p>{{ shareDesign.description }}</p></div>
        </div>
          </div>
        </div>
      </template>
      <p v-else>Приглашение недоступно для отправки.</p>
    </BaseDialog>
    <CelebrationBurst :trigger="burst" fountain />
    <h2>{{ view === 'purchases' ? 'История покупок' : 'Мои открытки' }}</h2>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <GiftCertificatesPanel :config="paymentConfig" :orders="orders" :disabled="paymentLocked" :payment-blocked="telegramPaymentBlocked" :telegram="telegram.active.value" @changed="refreshGifts" @refresh="refreshPayment" @stars="openStarsInvoice" @simulate="simulatePayment" />
    <div v-show="view !== 'purchases'" class="editor-content">
    <BaseNotice v-if="paymentConfig?.mode === 'yookassa_test'" kind="info">Тестовая оплата ЮKassa. Используйте только тестовую карту, реальные деньги не списываются.</BaseNotice>
    <BaseNotice v-if="paymentNotice" kind="info">{{ paymentNotice }}</BaseNotice>
    <BaseNotice v-if="invoiceOpen" kind="info">Счёт открыт в Telegram. Дождитесь закрытия окна оплаты.</BaseNotice>
    <BaseButton v-if="paymentPending || paymentNotice || !ordersVerified || checkoutUnconfirmed" variant="secondary" :loading="paymentSyncing" :disabled="busy || invoiceOpen" block @click="syncPaymentState">Обновить заказы</BaseButton><BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="!rows.length">Открыток пока нет.</p>
    <article v-for="row in rows" :key="row.id" class="editor-content invitation-record" :data-invitation-id="row.id" :class="{ 'invitation-highlight': row.id === props.highlightOrder }">
      <strong>{{ row.content.recipient || row.snapshot.template.title }}</strong><small>{{ row.status === 'published' && expired(row) ? 'Срок действия истёк' : statusLabels[row.status] }} · {{ row.snapshot.category_label }} · v{{ row.template_version }}</small>
      <p v-if="row.attachments?.length">Медиафайлов: {{ row.attachments.length }}</p>
      <p v-if="row.expires_at">Ссылка действует до {{ new Date(row.expires_at).toLocaleString('ru-RU') }}</p>
      <p v-if="row.pin_enabled">Защищено PIN-кодом.</p><p v-if="row.opens_at">Открытие: {{ new Date(row.opens_at).toLocaleString('ru-RU') }}</p>
      <p v-if="row.opened_at">Получатель открыл открытку.</p>
      <template v-if="row.response">
        <p>Ответ: {{ row.meeting_agreement ? 'Первоначальное предложение' : row.response.gift ? 'Получено пожелание' : replyLabels[row.response.decision] }}</p>
        <dl v-if="Object.keys(row.response.answers).length || row.response.gift" class="recipient-summary">
          <template v-for="field in choiceFields" :key="field.id"><template v-if="row.response.answers[field.id]"><dt>{{ field.label }}</dt><dd>{{ row.response.answers[field.id] }}</dd></template></template>
          <template v-if="row.response.gift?.choice"><dt>Идея для подарка</dt><dd>{{ row.response.gift.choice }}</dd></template>
          <template v-if="row.response.gift?.note"><dt>Пожелание</dt><dd>{{ row.response.gift.note }}</dd></template>
        </dl>
        <LocationLinks v-if="row.response.location || row.response.answers.place" :location="row.response.location" :place="row.response.answers.place" />
      </template>
            <template v-if="row.status === 'draft'">
        <template v-if="!activeOrder(row.id)">
          <BaseButton variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="edit(row)">Редактировать открытку</BaseButton>
          <BaseButton :disabled="telegramPaymentBlocked || paymentLocked || editing?.id === row.id || !publicationAvailable" @click="publish(row)">{{ paymentConfig?.premium_available ? 'Выбрать тариф' : 'Оплатить публикацию' }}</BaseButton>
          <BaseButton variant="secondary" :disabled="paymentLocked || editing?.id === row.id" @click="showRedeem(row)">Использовать подарочный сертификат</BaseButton>
          <p v-if="telegramPaymentBlocked">Оплата Telegram Stars пока недоступна.</p><p v-else-if="paymentConfig && !publicationAvailable">Оплата пока недоступна.</p>
        </template>
        <template v-else>
          <template v-for="order in orders.filter(item => item.invitation_id === row.id && item.status !== 'canceled')" :key="order.id">
            <p>{{ paymentLabels[order.status] }} · {{ paymentAmount(order.amount_minor, order.mode) }}</p>
            <div class="payment-actions">
              <BaseButton v-if="order.status === 'pending' && order.confirmation_url && order.mode === 'telegram_stars' && telegram.active.value" :disabled="paymentLocked" @click="openStarsInvoice(order)">Оплатить Stars</BaseButton><a v-else-if="order.status === 'pending' && order.confirmation_url && order.mode !== 'telegram_stars' && (!telegram.active.value || order.mode === 'mock')" :href="order.confirmation_url" class="ui-button ui-button--primary" rel="noreferrer" @click="markPaymentVisit(order.id)">Перейти к оплате</a>
              <BaseButton v-if="['creating','pending'].includes(order.status) && (order.mode === 'telegram_stars' || hasPaymentVisit(order.id))" variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="refreshPayment(order)">Проверить оплату</BaseButton>
            </div>
            <template v-if="paymentConfig?.mode === 'mock' && order.mode === 'mock' && order.status === 'pending'">
              <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
              <BaseButton :disabled="busy || invoiceOpen || paymentSyncing" @click="simulatePayment(order, 'succeeded')">Подтвердить тестовую оплату</BaseButton>
              <BaseButton variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="simulatePayment(order, 'canceled')">Отменить тестовую оплату</BaseButton>
            </template>
          </template>
        </template>
      </template>
      <template v-if="row.status === 'published'">
        <p>Доступно правок: {{ row.edit_credits }}</p>
        <BaseButton v-if="row.edit_credits > 0 && !expired(row)" variant="secondary" :disabled="busy || row.pending_payment" @click="edit(row)">Редактировать опубликованную открытку</BaseButton>
        <p v-if="telegramPaymentBlocked || paymentConfig?.mode === 'disabled'">Дополнительные услуги пока недоступны.</p>
        <div v-else-if="paymentConfig && !row.pending_payment" class="ui-action-group">
          <BaseButton v-for="addon in paymentConfig.addons.filter(a => a.enabled && (a.extension_days > 0 || !expired(row)))" :key="addon.product" variant="secondary" :disabled="paymentLocked || editing?.id === row.id" @click="buyAddon(row, addon)">{{ addon.label }}</BaseButton>
        </div>
        <template v-for="order in addonOrders(row)" :key="order.id">
          <p>{{ order.label }} · {{ paymentLabels[order.status] }} · {{ paymentAmount(order.amount_minor, order.mode) }}</p>
          <div class="payment-actions">
            <BaseButton v-if="order.status === 'pending' && order.confirmation_url && order.mode === 'telegram_stars' && telegram.active.value" :disabled="paymentLocked" @click="openStarsInvoice(order)">Оплатить Stars</BaseButton><a v-else-if="order.status === 'pending' && order.confirmation_url && order.mode !== 'telegram_stars' && (!telegram.active.value || order.mode === 'mock')" :href="order.confirmation_url" class="ui-button ui-button--primary" rel="noreferrer" @click="markPaymentVisit(order.id)">Перейти к оплате</a>
            <BaseButton v-if="['creating','pending'].includes(order.status) && (order.mode === 'telegram_stars' || hasPaymentVisit(order.id))" variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="refreshPayment(order)">Проверить оплату</BaseButton>
          </div>
          <template v-if="paymentConfig?.mode === 'mock' && order.mode === 'mock' && order.status === 'pending'">
            <BaseNotice kind="info">Тестовый заказ. Деньги не списываются.</BaseNotice>
            <BaseButton :disabled="busy || invoiceOpen || paymentSyncing" @click="simulatePayment(order, 'succeeded')">Подтвердить тестовую оплату</BaseButton>
            <BaseButton variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="simulatePayment(order, 'canceled')">Отменить тестовую оплату</BaseButton>
          </template>
        </template>
      </template>
      <template v-if="row.status === 'published' && row.token"><template v-if="!expired(row)"><p>Скопируйте ссылку и отправьте её получателю в своей переписке.</p><NuxtLink :to="'/invite/' + row.token" class="back-link" target="_blank" rel="noopener noreferrer">Открыть ссылку</NuxtLink><input class="ui-input" aria-label="Ссылка на открытку" :value="origin + '/invite/' + row.token" readonly><BaseButton @click="copy(row)">Копировать ссылку</BaseButton><BaseButton variant="secondary" :disabled="sharing" @click="showShare(row)">Поделиться приглашением</BaseButton><ShareQr v-if="origin" :url="invitationUrl(row)" :send-telegram="nativeTelegramShare ? () => shareTelegram(row, 'qr') : undefined" :sharing="sharing" /></template><BaseButton variant="secondary" :disabled="busy || row.pending_payment" @click="ask(row, 'revoke')">Отключить ссылку</BaseButton></template>
      <div class="payment-actions">
        <BaseButton v-if="!(row.status === 'published' && row.token)" variant="secondary" :disabled="busy || (row.status === 'draft' && !!activeOrder(row.id))" @click="ask(row, 'delete')">Удалить открытку</BaseButton>
        <BaseButton variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="duplicateTarget = row; duplicateDialog = true"><Copy :size="17" aria-hidden="true" />Создать копию</BaseButton>
      </div>
      <MeetingCalendar v-if="!row.meeting_agreement && row.response?.decision === 'accepted' && row.response.answers.date && row.response.answers.time && row.status === 'published' && !expired(row)" :details="{ date: row.response.answers.date, time: row.response.answers.time, place: row.response.answers.place ?? '', location: row.response.location ?? null }" :version="0" :reminder-endpoint="telegramLinked ? '/api/invitations/' + row.id + '/reminder' : undefined" />
      <MeetingAgreementPanel v-if="row.meeting_agreement && row.status === 'published' && !expired(row)" :initial="row.meeting_agreement" :endpoint="'/api/invitations/' + row.id + '/meeting'" side="author" :reminders-enabled="telegramLinked" />
      <ScheduledDelivery v-if="row.status === 'published' && !expired(row)" :invitation-id="row.id" :expires-at="row.expires_at" :disabled="busy || invoiceOpen || paymentSyncing" />
      <form v-if="editing?.id === row.id" class="editor-content" @submit.prevent="save">
        <p v-if="row.status === 'published'">При успешном сохранении будет использована одна оплаченная правка.</p>
        <label class="field">Имя получателя<input v-model="editing.content.recipient" class="ui-input" maxlength="40" placeholder="Например, Саша"></label>
        <label class="field">Послание<textarea v-model="editing.content.message" class="ui-input" maxlength="240" placeholder="Напишите послание" /></label>
        <label class="field">Тема<select v-model="editing.content.theme" class="ui-input"><option v-for="theme in editing.snapshot.template.themes" :key="theme" :value="theme">{{ themeLabels[theme] }}</option></select></label>
        <p v-if="editing.content.mode === 'invitation'">Дату, время, место и другие детали выбирает получатель.</p>
        <BackgroundEditor v-model="editing.content.background" :policy="editing.snapshot.template.background ?? defaultPolicy()" />
        <OpeningEditor v-if="custom.opening" v-model="custom.opening" v-model:opens-at="opensAt" v-model:pin="pin" :existing-pin="editing.pin_enabled" />
          <AccessEditor v-else v-model:opens-at="opensAt" v-model:pin="pin" v-model:remove-pin="removePin" :existing-pin="editing.pin_enabled" />
        <AttachmentPicker v-if="branding.mediaEnabled || editing.attachments.length" :model-value="selectedMedia" :assets="editorMedia" :disabled="busy || invoiceOpen || paymentSyncing" @update:model-value="setSelectedMedia" />
        <MediaLayoutEditor v-model="mediaLayout" :items="layoutItems" :disabled="busy || invoiceOpen || paymentSyncing" />
        <ExtraPagesEditor v-model="custom" :photos="branding.mediaEnabled || editing.attachments.length ? imageChoices : undefined" :disabled="busy || invoiceOpen || paymentSyncing" />
        <MeetingPlanEditor v-if="editing.content.mode === 'invitation'" v-model="custom" :disabled="busy || invoiceOpen || paymentSyncing || !!editing.meeting_agreement" />
        <GiftPlanEditor v-else-if="custom.gift" v-model="custom.gift" :disabled="busy || invoiceOpen || paymentSyncing" />
        <BaseButton v-else-if="availableGiftKind && !editing.response" variant="secondary" :disabled="busy || invoiceOpen || paymentSyncing" @click="addGift">Добавить сюрприз</BaseButton>
        <ScenarioEditor v-model="custom" :mode="editing.content.mode" :images="imageChoices" :disabled="busy || invoiceOpen || paymentSyncing" />
        <BaseButton type="submit" :disabled="busy || invoiceOpen || paymentSyncing">Сохранить изменения</BaseButton><BaseButton variant="secondary" @click="editing = null">Отмена</BaseButton>
      </form>
    </article>
    </div>
    <section v-show="view === 'purchases'" class="editor-content" aria-label="История покупок">
      <BaseButton v-if="!ordersVerified" variant="secondary" :loading="paymentSyncing" block @click="syncPaymentState">Обновить историю</BaseButton>
      <p v-else-if="!orders.length">У вас пока нет покупок.</p>
      <div v-for="order in visibleOrders" :key="order.id" class="purchase-history-row">
        <div><strong>{{ order.label }}</strong><small>{{ new Date(order.created_at).toLocaleDateString('ru-RU') }} · {{ paymentLabels[order.status] }}</small></div>
        <strong>{{ paymentAmount(order.amount_minor, order.mode) }}</strong>
      </div>
      <BasePagination :total="orders.length" :offset="orderOffset" :limit="orderLimit" @change="({ offset, limit }) => { orderOffset = offset; orderLimit = limit }" />
      <p v-if="paymentPending" class="demo-note">Незавершённые заказы можно проверить в разделе «Мои открытки».</p>
    </section>
    <BaseDialog v-model="redeemOpen" title="Подарочный сертификат" :close-disabled="busy">
      <p>Сертификат опубликует эту открытку. Код можно использовать только один раз.</p>
      <BaseField v-model="giftCode" label="Подарочный код" :max-length="43" :disabled="busy" autocomplete="off" />
      <BaseNotice v-if="giftError" kind="error">{{ giftError }}</BaseNotice>
      <BaseButton :loading="busy" :disabled="!/^[A-Za-z0-9_-]{43}$/.test(giftCode.trim())" block @click="redeemGift">Активировать сертификат</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" block @click="redeemOpen = false">Отмена</BaseButton>
    </BaseDialog>
    <BaseDialog v-model="duplicateDialog" title="Создать копию" :close-disabled="busy"><p>Будут скопированы оформление, послание и вложения. Оплата, ссылка, ответы, PIN и время открытия не переносятся.</p><BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice><BaseButton :loading="busy" @click="duplicateInvitation">Создать черновик</BaseButton><BaseButton variant="secondary" :disabled="busy" @click="duplicateDialog = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="checkoutDialog" title="Подтвердите заказ" :close-disabled="promoBusy">
      <template v-if="!checkoutAddon && paymentConfig?.premium_available">
        <BaseSegmented v-if="publicationOptions.length > 1" :model-value="publicationTier" :options="publicationOptions" label="Тариф публикации" :disabled="promoBusy" @update:model-value="selectPublicationTier" />
        <p v-if="publicationTier === 'premium'">90 дней публикации · 3 платные правки уже включены</p>
        <p v-else>30 дней публикации · правки приобретаются отдельно</p>
      </template>
      <CheckoutSummary v-if="paymentConfig && checkoutPrice" :label="checkoutPrice.label" :amount="promoQuote && !checkoutAddon ? promoQuote.amount_minor : checkoutPrice.amount_minor" :old-amount="promoQuote && !checkoutAddon ? promoQuote.original_amount_minor : checkoutPrice.old_amount_minor" :mode="paymentConfig.mode" />
      <template v-if="!checkoutAddon">
        <BaseField v-model="promoInput" label="Промокод" :max-length="32" :disabled="promoBusy || busy" autocomplete="off" />
        <BaseButton v-if="!promoQuote" variant="secondary" :loading="promoBusy" :disabled="!normalizedPromo || !/^[A-Z0-9][A-Z0-9_-]{2,31}$/.test(normalizedPromo)" @click="applyPromo">Применить</BaseButton>
        <BaseNotice v-if="promoError" kind="error">{{ promoError }}</BaseNotice>
        <BaseButton v-if="normalizedPromo" variant="ghost" :disabled="promoBusy" @click="resetPromo">Без промокода</BaseButton>
        <p v-if="promoQuote" class="demo-note">Скидка подтверждена сервером. Цена будет повторно проверена при создании заказа.</p>
      </template><p v-if="checkoutAddon">Правок: {{ checkoutAddon.edit_credits }}. <template v-if="checkoutAddon.extension_days">Продление на {{ checkoutAddon.extension_days }} дней с конца текущего срока или с момента оплаты, если срок истёк.</template></p><p v-else>После подтверждения оплаты ссылка будет действовать {{ publicationTier === 'premium' ? 90 : (paymentConfig?.validity_days ?? 30) }} дней.</p><p class="demo-note"><NuxtLink to="/offer" target="_blank" rel="noopener">Условия публикации и возврата</NuxtLink> · <NuxtLink to="/privacy" target="_blank" rel="noopener">Конфиденциальность</NuxtLink></p><PaymentContactField v-if="paymentConfig?.mode === 'yookassa_live'" v-model="checkoutContact" :error="checkoutContactError" /><BaseButton :loading="busy" :disabled="paymentLocked || promoBusy || (!checkoutAddon && (!promoValid || !selectedPublicationAvailable))" @click="startPayment">Перейти к оплате</BaseButton><BaseButton variant="secondary" @click="checkoutDialog = false">Отмена</BaseButton></BaseDialog>
    <BaseDialog v-model="dialog" title="Подтвердите действие"><p>{{ confirm?.operation === 'revoke' ? 'Получатель больше не сможет открыть ссылку.' : 'Открытка и её ответ будут удалены.' }}</p><BaseButton :loading="busy" @click="execute">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </section>
</template>
<style scoped>
.share-social-preview{border:1px solid var(--line,#e6dce1);border-radius:16px;overflow:hidden;background:#fff;color:#352630}.share-social-preview img{width:100%;height:auto;display:block}.share-social-preview>div{padding:12px;display:grid;gap:5px}.share-social-preview small{color:#a8295e;font-size:.75rem}.share-social-preview strong{font-weight:800}.share-social-preview p,.share-note{font-size:.85rem;color:#756570}.share-message-preview{padding:14px;border-radius:14px;background:#faeff3;display:grid;gap:8px}.share-message-preview a{color:#a8295e;text-decoration:underline;font-weight:750}.share-dialog{width:min(860px,calc(100% - 24px))}.share-layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:24px;align-items:start}.share-compose,.share-preview{display:grid;gap:12px;min-width:0}.share-count{color:var(--muted);text-align:right;margin-top:-8px}.share-message-preview p{white-space:pre-wrap;overflow-wrap:anywhere}.share-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.share-actions>.ui-button--block{grid-column:1/-1}.share-compose textarea{resize:vertical;min-height:110px}@media(max-width:640px){.share-layout{grid-template-columns:minmax(0,1fr);gap:16px}}
.payment-actions{display:flex;flex-wrap:wrap;gap:8px}.payment-actions>*{flex:1 1 180px}
.purchase-history-row{display:flex;align-items:start;justify-content:space-between;flex-wrap:wrap;gap:6px 16px;padding:12px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
.purchase-history-row:last-of-type{border-bottom:0}
.purchase-history-row>div{display:grid;gap:3px;min-width:0}
.purchase-history-row small{color:var(--muted)}
.purchase-history-row>strong{margin-inline-start:auto}
.invitation-highlight{box-shadow:0 0 0 3px color-mix(in srgb, var(--brand-primary) 40%, transparent);border-radius:12px}
</style>
