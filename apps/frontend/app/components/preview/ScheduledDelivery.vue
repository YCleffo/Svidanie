<script setup lang="ts">
import { CalendarClock, Copy } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import { localDateTime, utcDateTime } from '#shared/utils/invitation-access'

const props = defineProps<{ invitationId: string, expiresAt: string | null, disabled?: boolean }>()
type Status = 'awaiting' | 'ready' | 'sending' | 'sent' | 'cancelled' | 'failed' | 'uncertain'
interface Delivery { send_at: string, status: Status, consent_url: string | null }
interface Config { available: boolean, delivery: Delivery | null }
const labels: Record<Status, string> = {
  awaiting: 'Ожидает согласия получателя', ready: 'Запланировано', sending: 'Отправляется',
  sent: 'Отправлено', cancelled: 'Отменено', failed: 'Не доставлено', uncertain: 'Доставка не подтверждена',
}
const open = ref(false)
const busy = ref(false)
const config = ref<Config | null>(null)
const sendAt = ref('')
const consentUrl = ref('')
const error = ref('')
const notice = ref('')
const path = computed(() => '/api/invitations/' + props.invitationId + '/delivery')
const request = { retry: 0, timeout: 15000 } as const
const delivery = computed(() => config.value?.delivery)
const editable = computed(() => config.value?.available && (!delivery.value || ['awaiting', 'cancelled', 'failed'].includes(delivery.value.status)))
const cancellable = computed(() => delivery.value && ['awaiting', 'ready'].includes(delivery.value.status))
const validDate = computed(() => {
  const ms = Date.parse(sendAt.value)
  return Number.isFinite(ms) && ms > Date.now() + 120000 && ms < Date.now() + 30 * 86400000 && (!props.expiresAt || ms < Date.parse(props.expiresAt))
})
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    config.value = await $fetch<Config>(path.value, request)
    if (delivery.value) sendAt.value = localDateTime(delivery.value.send_at)
    if (delivery.value?.status !== 'awaiting') consentUrl.value = ''
  } catch { config.value = null; error.value = 'Не удалось проверить расписание.' }
  finally { busy.value = false }
}
function show() { open.value = true; notice.value = ''; void load() }
async function save() {
  if (busy.value || !editable.value || !validDate.value) return
  busy.value = true; error.value = ''; notice.value = ''; consentUrl.value = ''
  try {
    const row = await $fetch<Delivery>(path.value, { ...request, method: 'PUT', body: { send_at: utcDateTime(sendAt.value) } })
    config.value = { available: true, delivery: row }
    consentUrl.value = row.consent_url ?? ''
    notice.value = 'Передайте ссылку подключения получателю. Предыдущая ссылка подключения больше не действует.'
  } catch { error.value = 'Не удалось подтвердить расписание. Обновите статус перед повторной попыткой.'; config.value = null }
  finally { busy.value = false }
}
async function cancel() {
  if (busy.value || !cancellable.value) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const row = await $fetch<Delivery>(path.value, { ...request, method: 'DELETE' })
    config.value = { available: config.value?.available ?? false, delivery: row }
    consentUrl.value = ''
    notice.value = 'Отправка отменена.'
  } catch { error.value = 'Не удалось отменить отправку. Обновите статус.'; config.value = null }
  finally { busy.value = false }
}
async function copy() {
  try { await navigator.clipboard.writeText(consentUrl.value); notice.value = 'Ссылка скопирована.' }
  catch { notice.value = 'Скопируйте ссылку вручную.' }
}
watch(open, value => { if (!value) { consentUrl.value = ''; notice.value = '' } })
</script>

<template>
  <BaseButton variant="secondary" :disabled="disabled" @click="show"><CalendarClock :size="17" aria-hidden="true" />Запланировать отправку</BaseButton>
  <BaseDialog v-model="open" title="Отложенная отправка" :close-disabled="busy">
    <div class="editor-content">
      <p>Бот отправит ссылку на опубликованную открытку в выбранное время, если получатель заранее подтвердит согласие. Таймер открытия открытки настраивается отдельно.</p>
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseNotice v-if="notice" kind="info">{{ notice }}</BaseNotice>
      <p v-if="delivery" role="status">{{ labels[delivery.status] }} · {{ new Date(delivery.send_at).toLocaleString() }}</p>
      <BaseNotice v-if="delivery?.status === 'uncertain'" kind="info">Telegram не подтвердил результат. Повторная автоматическая отправка отключена во избежание дубликатов.</BaseNotice>
      <p v-if="config && !config.available">Для планирования требуется настроенный бот и единый публичный HTTPS-адрес.</p>
      <form v-if="editable" class="editor-content" @submit.prevent="save">
        <BaseTemporalPicker v-model="sendAt" mode="datetime-local" label="Дата и время отправки (местное время)" required />
        <p class="demo-note">От 2 минут до 30 дней, до окончания срока действия открытки.</p>
        <BaseButton type="submit" :disabled="!validDate" :loading="busy">{{ delivery?.status === 'awaiting' ? 'Обновить расписание и ссылку' : 'Создать расписание' }}</BaseButton>
      </form>
      <template v-if="consentUrl">
        <label class="field">Ссылка для согласия получателя<input class="ui-input" readonly :value="consentUrl"></label>
        <BaseButton variant="secondary" @click="copy"><Copy :size="17" aria-hidden="true" />Копировать ссылку подключения</BaseButton>
      </template>
      <BaseButton v-if="cancellable" variant="secondary" :disabled="busy" @click="cancel">Отменить отправку</BaseButton>
      <BaseButton variant="ghost" :loading="busy" @click="load">Обновить статус</BaseButton>
    </div>
  </BaseDialog>
</template>
