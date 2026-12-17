<script setup lang="ts">
import { CalendarPlus, Download, RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import { calendarFile, googleCalendarUrl, meetingInstant, offsetLabel, type CalendarZone, type ReminderLead } from '#shared/utils/meeting-calendar'
import type { MeetingDetails } from '#shared/types/invitations'

const props = defineProps<{ details: MeetingDetails, version: number, reminderEndpoint?: string }>()
type Reminder = { version: number, meeting_at: string, due_at: string, lead_minutes: ReminderLead, status: 'ready' | 'sending' | 'sent' | 'cancelled' | 'failed' | 'uncertain' }
type Config = { available: boolean, reminder: Reminder | null }
const open = ref(false)
const zone = ref<CalendarZone>('local')
const duration = ref(60)
const lead = ref<ReminderLead>(60)
const calendar = ref<'google' | 'apple' | 'other'>('google')
const calendarOptions = [{ value: 'google', label: 'Google' }, { value: 'apple', label: 'Apple / iOS' }, { value: 'other', label: 'Другой' }] as const
const config = ref<Config | null>(null)
const busy = ref(false)
const error = ref('')
const notice = ref('')
const offsets = Array.from({ length: 105 }, (_, index) => -720 + index * 15)
const instant = computed(() => meetingInstant(props.details, zone.value))
const complete = computed(() => !!props.details.date && !!props.details.time)
const googleUrl = computed(() => instant.value ? googleCalendarUrl(props.details, instant.value.start, duration.value) : '')
const request = { retry: 0, timeout: 10000 } as const
const reminder = computed(() => config.value?.reminder)
const labels: Record<Reminder['status'], string> = { ready: 'Запланировано', sending: 'Отправляется', sent: 'Отправлено', cancelled: 'Отменено', failed: 'Не доставлено', uncertain: 'Доставка не подтверждена' }
const canSchedule = computed(() => !!instant.value && instant.value.start.getTime() - lead.value * 60000 > Date.now() && config.value?.available && !['sent', 'sending', 'uncertain'].includes(reminder.value?.status ?? ''))
let uid: string | undefined
function download() {
  if (!instant.value) return
  uid ??= crypto.randomUUID()
  const url = URL.createObjectURL(new Blob([calendarFile(props.details, instant.value.start, duration.value, lead.value, uid)], { type: 'text/calendar;charset=utf-8' }))
  const anchor = document.createElement('a')
  anchor.href = url; anchor.download = 'lovrenta-meeting.ics'
  document.body.append(anchor); anchor.click(); anchor.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
async function load() {
  if (!props.reminderEndpoint || busy.value) return
  busy.value = true; error.value = ''
  try { config.value = await $fetch<Config>(props.reminderEndpoint, request) }
  catch { config.value = null; error.value = 'Не удалось получить статус напоминания.' }
  finally { busy.value = false }
}
function show() { open.value = true; error.value = ''; notice.value = ''; void load() }
async function save() {
  if (!props.reminderEndpoint || !instant.value || !canSchedule.value || busy.value) return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const value = await $fetch<Reminder>(props.reminderEndpoint, { ...request, method: 'PUT', body: { version: props.version, meeting_at: instant.value.iso, lead_minutes: lead.value } })
    config.value = { available: true, reminder: value }
    notice.value = 'Настройка напоминания сохранена.'
  } catch { config.value = null; error.value = 'Не удалось подтвердить расписание. Проверьте срок действия открытки, время и статус встречи.' }
  finally { busy.value = false }
}
async function cancel() {
  if (!props.reminderEndpoint || busy.value || reminder.value?.status !== 'ready') return
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const value = await $fetch<Reminder>(props.reminderEndpoint, { ...request, method: 'DELETE' })
    config.value = { available: config.value?.available ?? false, reminder: value }
    notice.value = 'Напоминание отменено.'
  } catch { config.value = null; error.value = 'Не удалось подтвердить отмену. Обновите статус.' }
  finally { busy.value = false }
}
</script>

<template>
  <template v-if="complete">
    <BaseButton variant="secondary" block @click="show"><CalendarPlus :size="18" aria-hidden="true" />Календарь и напоминания</BaseButton>
    <BaseDialog v-model="open" title="Календарь и напоминания" :close-disabled="busy">
      <div class="editor-content">
        <p>{{ details.date }} · {{ details.time }}{{ details.place ? ' · ' + details.place : '' }}</p>
        <p class="demo-note">Уточните часовой пояс места встречи. Он используется для перевода согласованного местного времени в абсолютное время календаря и Telegram.</p>
        <label class="field">Часовой пояс<select v-model="zone" class="ui-input" :disabled="busy"><option value="local">Часовой пояс этого устройства{{ instant && zone === 'local' ? ' (UTC' + offsetLabel(instant.offset) + ')' : '' }}</option><option v-for="offset in offsets" :key="offset" :value="offset">UTC{{ offsetLabel(offset) }}</option></select></label>
        <BaseNotice v-if="!instant" kind="error">Это время недоступно в выбранном часовом поясе. Укажите точное смещение UTC.</BaseNotice>
        <label class="field">Продолжительность<select v-model.number="duration" class="ui-input"><option :value="30">30 минут</option><option :value="60">1 час</option><option :value="90">1,5 часа</option><option :value="120">2 часа</option><option :value="180">3 часа</option></select></label>
        <div class="field"><span class="field-label">Напомнить заранее</span><BaseSegmented v-model="lead" :options="[{ value: 15, label: '15 мин' }, { value: 60, label: '1 час' }, { value: 1440, label: '1 день' }]" label="Напомнить заранее" :disabled="busy" compact /></div>
        <BaseSegmented v-model="calendar" :options="[...calendarOptions]" label="Календарь" compact />
        <a v-if="calendar === 'google' && googleUrl" :href="googleUrl" class="ui-button ui-button--primary" target="_blank" rel="noopener noreferrer">Добавить в Google Calendar</a>
        <BaseButton v-else :disabled="!instant" block @click="download"><Download :size="17" aria-hidden="true" />{{ calendar === 'apple' ? 'Добавить в Apple Calendar (ICS)' : 'Скачать ICS для другого календаря' }}</BaseButton>
        <p v-if="calendar === 'apple'" class="demo-note">На iPhone, iPad или Mac откройте скачанный файл в приложении «Календарь» и подтвердите добавление.</p>
        <p class="demo-note">ICS включает напоминание. В Google Calendar проверьте настройки уведомления перед сохранением. Импортированные события не обновляются автоматически при отмене встречи.</p>
        <template v-if="reminderEndpoint">
          <h3>Напоминание в Telegram</h3>
          <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
          <BaseNotice v-if="notice" kind="info">{{ notice }}</BaseNotice>
          <p v-if="reminder" role="status">{{ labels[reminder.status] }} · {{ new Date(reminder.due_at).toLocaleString('ru-RU') }}</p>
          <p v-if="config && !config.available">Включите уведомления в Telegram в личном кабинете.</p>
          <BaseButton v-if="config?.available && !['sent', 'sending', 'uncertain'].includes(reminder?.status ?? '')" :disabled="busy || !canSchedule" block @click="save">Запланировать напоминание себе</BaseButton>
          <BaseButton v-if="reminder?.status === 'ready'" variant="secondary" :disabled="busy" block @click="cancel">Отменить напоминание</BaseButton>
          <BaseButton variant="ghost" :disabled="busy" block @click="load"><RefreshCw :size="16" aria-hidden="true" />Обновить статус</BaseButton>
        </template>
      </div>
    </BaseDialog>
  </template>
</template>
