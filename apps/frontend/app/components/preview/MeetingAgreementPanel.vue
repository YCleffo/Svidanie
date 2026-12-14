<script setup lang="ts">
import { CalendarCheck, RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import BaseLocationPicker from '~/components/ui/BaseLocationPicker.vue'
import LocationLinks from '~/components/ui/LocationLinks.vue'
import MeetingCalendar from './MeetingCalendar.vue'
import type { MeetingAgreement, MeetingDetails } from '#shared/types/invitations'

const props = withDefaults(defineProps<{ endpoint: string, side: 'author' | 'recipient', initial?: MeetingAgreement | null, remindersEnabled?: boolean }>(), { initial: null, remindersEnabled: true })
const agreement = ref<MeetingAgreement | null>(props.initial ?? null)
const busy = ref(false)
const error = ref('')
const editing = ref(false)
const cancelOpen = ref(false)
const draft = ref<MeetingDetails>({ date: '', time: '', place: '', location: null })
const request = { retry: 0, timeout: 10000 } as const
const labels = { date: 'Дата', time: 'Время', place: 'Место' }
const complete = (details: MeetingDetails) => !!agreement.value?.fields.every(field => !!details[field]?.trim() || (field === 'place' && !!details.location))
const canConfirm = computed(() => agreement.value?.status === 'pending' && agreement.value.proposer !== props.side && complete(agreement.value.details))
const valid = computed(() => complete(draft.value))
const statusText = computed(() => {
  const value = agreement.value
  if (!value) return ''
  if (value.status === 'confirmed') return 'Встреча согласована'
  if (value.status === 'cancelled') return 'Согласование отменено'
  return value.proposer === props.side ? 'Ожидает подтверждения другой стороны' : 'Предложение ожидает вашего решения'
})
function begin() {
  if (!agreement.value) return
  draft.value = JSON.parse(JSON.stringify(agreement.value.details)) as MeetingDetails
  editing.value = true; error.value = ''
}
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    agreement.value = await $fetch<MeetingAgreement>(props.endpoint, request)
    editing.value = false
  } catch { error.value = 'Не удалось получить актуальные детали встречи.' }
  finally { busy.value = false }
}
async function change(action: 'confirm' | 'propose' | 'cancel') {
  if (!agreement.value || busy.value || (action === 'propose' && !valid.value)) return
  busy.value = true; error.value = ''
  try {
    agreement.value = await $fetch<MeetingAgreement>(props.endpoint, { ...request, method: 'POST', body: {
      version: agreement.value.version, action, ...(action === 'propose' ? { details: draft.value } : {}),
    } })
    editing.value = false; cancelOpen.value = false
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    error.value = status === 409 ? 'Детали уже изменились или действие недоступно. Обновите статус.' : 'Не удалось подтвердить действие. Обновите статус перед повторной попыткой.'
    cancelOpen.value = false
  } finally { busy.value = false }
}
watch(() => props.initial, value => {
  if (value && (!agreement.value || value.version > agreement.value.version)) { agreement.value = value; editing.value = false }
})
onMounted(() => { if (!agreement.value) void load() })
</script>

<template>
  <section class="meeting-agreement editor-content" aria-label="Согласование встречи">
    <div class="meeting-agreement-heading">
      <h3><CalendarCheck :size="19" aria-hidden="true" /> Согласование встречи</h3>
      <BaseButton icon-only variant="secondary" :disabled="busy" title="Обновить согласование" aria-label="Обновить согласование" @click="load"><RefreshCw :size="17" aria-hidden="true" /></BaseButton>
    </div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <p v-if="busy && !agreement" role="status">Загрузка деталей…</p>
    <template v-if="agreement">
      <strong role="status">{{ statusText }}</strong>
      <dl class="recipient-summary">
        <template v-for="field in agreement.fields" :key="field">
          <dt>{{ labels[field] }}</dt>
          <dd>{{ agreement.details[field] || (field === 'place' && agreement.details.location ? 'Точка на карте' : 'Не выбрано') }}</dd>
        </template>
      </dl>
      <LocationLinks v-if="agreement.details.location || agreement.details.place" :place="agreement.details.place" :location="agreement.details.location" />
      <p v-if="agreement.status === 'pending'" class="demo-note">Дата и время указаны как местное время встречи. Подтверждение необходимо от другой стороны.</p>
      <form v-if="editing && agreement.status === 'pending'" class="editor-content" @submit.prevent="change('propose')">
        <fieldset :disabled="busy" class="meeting-agreement-fields">
          <BaseTemporalPicker v-if="agreement.fields.includes('date')" v-model="draft.date" mode="date" label="Новая дата" required preserve-existing />
          <BaseTemporalPicker v-if="agreement.fields.includes('time')" v-model="draft.time" mode="time" label="Новое время" :related-date="draft.date || undefined" required preserve-existing />
          <BaseLocationPicker v-if="agreement.fields.includes('place')" v-model="draft.place" v-model:location="draft.location" label="Новое место" required />
        </fieldset>
        <BaseButton type="submit" :disabled="busy || !valid" block>Отправить предложение</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" block @click="editing = false">Назад</BaseButton>
      </form>
      <template v-else-if="agreement.status === 'pending'">
        <BaseButton v-if="canConfirm" :disabled="busy" block @click="change('confirm')">Подтвердить детали</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" block @click="begin">Предложить изменения</BaseButton>
      </template>
      <MeetingCalendar v-if="agreement.status === 'confirmed'" :details="agreement.details" :version="agreement.version" :reminder-endpoint="side === 'author' && remindersEnabled ? endpoint.replace(/\/meeting$/, '/reminder') : undefined" />
      <BaseButton v-if="agreement.status !== 'cancelled'" variant="ghost" :disabled="busy" block @click="cancelOpen = true">Отменить встречу</BaseButton>
    </template>
    <BaseDialog v-model="cancelOpen" title="Отменить встречу?" :close-disabled="busy">
      <p>Согласование будет завершено. Отмену нельзя отозвать.</p>
      <BaseButton :loading="busy" @click="change('cancel')">Отменить встречу</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="cancelOpen = false">Назад</BaseButton>
    </BaseDialog>
  </section>
</template>
<style scoped>
.meeting-agreement{min-width:0;margin-block:12px;padding:14px;border:1px solid var(--line);border-radius:var(--radius-lg,16px)}
.meeting-agreement-heading{display:flex;align-items:center;justify-content:space-between;gap:8px}
.meeting-agreement-heading h3{display:flex;align-items:center;gap:8px;font-size:1rem;margin:0}
.meeting-agreement-fields{display:grid;gap:12px;border:0;padding:0;min-width:0}
</style>
