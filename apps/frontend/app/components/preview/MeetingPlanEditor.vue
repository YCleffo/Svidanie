<script setup lang="ts">
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import BaseLocationPicker from '~/components/ui/BaseLocationPicker.vue'
import MeetingChoice from './MeetingChoice.vue'
import { choiceFields, defaultMeetingPlan, meetingPlanError, type ChoiceKey, type ChoiceOwner, type ScenarioCustomization } from '#shared/utils/recipient-flow'

const model = defineModel<ScenarioCustomization>({ required: true })
defineProps<{ disabled?: boolean }>()
const plan = computed(() => model.value.meeting ?? defaultMeetingPlan())
function ensurePlan() {
  model.value.meeting ??= defaultMeetingPlan()
  return model.value.meeting
}
function owner(field: ChoiceKey, value: ChoiceOwner) {
  const current = ensurePlan()
  if (value === 'author') current.owners[field] = value
  else {
    current.owners = Object.fromEntries(Object.entries(current.owners).filter(([key]) => key !== field))
    current.values = Object.fromEntries(Object.entries(current.values).filter(([key]) => key !== field))
    if (field === 'place') current.location = null
  }
}
function setValue(field: ChoiceKey, value: string | undefined) {
  const current = ensurePlan()
  if (value) current.values[field] = value
  else current.values = Object.fromEntries(Object.entries(current.values).filter(([key]) => key !== field))
}
const groupId = useId()
const issue = computed(() => meetingPlanError(model.value.meeting))
</script>
<template>
  <fieldset class="meeting-plan" :disabled="disabled">
    <legend>Детали встречи</legend>
    <p class="meeting-hint">Реши, что выберешь ты, а что оставишь получателю.</p>
    <div v-for="field in choiceFields" :key="field.id" class="meeting-field">
      <div class="meeting-heading">
        <strong>{{ field.label }}</strong>
        <div class="meeting-owner" role="radiogroup" :aria-label="'Кто выбирает: ' + field.label">
          <label v-for="who in (['author', 'recipient'] as const)" :key="who">
            <input type="radio" :name="'meeting-owner-' + field.id + '-' + groupId" :value="who" :checked="(plan.owners[field.id] ?? 'recipient') === who" @change="owner(field.id, who)">
            <span><i aria-hidden="true" />{{ who === 'author' ? 'Я' : 'Получатель' }}</span>
          </label>
        </div>
      </div>
      <template v-if="plan.owners[field.id] === 'author'">
        <BaseTemporalPicker v-if="field.type === 'date' || field.type === 'time'" :model-value="plan.values[field.id]" :mode="field.type" :label="field.label" :related-date="field.type === 'time' ? plan.values.date : undefined" preserve-existing @update:model-value="setValue(field.id, $event)" />
        <BaseLocationPicker v-else-if="field.id === 'place'" :model-value="plan.values.place" :location="plan.location" :label="field.label" :placeholder="field.placeholder" @update:model-value="setValue('place', $event)" @update:location="ensurePlan().location = $event" />
        <MeetingChoice v-else-if="field.id === 'food' || field.id === 'drinks' || field.id === 'activity'" :field="field.id" :label="field.label" :placeholder="field.placeholder" :model-value="plan.values[field.id]" :options="model.options[field.id]" @update:model-value="setValue(field.id, $event)" />
      </template>
    </div>
    <p v-if="issue" class="meeting-hint" role="status">{{ issue }}</p>
  </fieldset>
</template>
<style scoped>
.meeting-plan{display:grid;gap:9px;min-width:0;margin:10px 0;padding:0;border:0}.meeting-plan legend{font-size:1.15rem;font-weight:800;margin-bottom:6px}.meeting-hint{font-size:.84rem;color:var(--muted,#776673);line-height:1.4}.meeting-field{display:grid;gap:9px;padding:10px 0;border-bottom:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 12%,transparent)}.meeting-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.meeting-heading strong{font-size:.94rem}.meeting-owner{display:inline-flex;gap:2px;padding:3px;border-radius:999px;background:color-mix(in srgb,var(--brand-primary,#a8295e) 8%,transparent);font-size:.74rem}.meeting-owner label{position:relative;cursor:pointer}.meeting-owner input{position:absolute;opacity:0;width:1px;height:1px}.meeting-owner span{display:flex;align-items:center;gap:5px;padding:5px 9px;border-radius:999px;white-space:nowrap;transition:background .16s,color .16s}.meeting-owner i{width:11px;height:11px;border:1px solid currentColor;border-radius:50%;display:grid;place-items:center}.meeting-owner input:checked+span{background:var(--brand-primary,#a8295e);color:var(--brand-foreground,#fff)}.meeting-owner input:checked+span i:after{content:"";width:5px;height:5px;background:currentColor;border-radius:50%}.meeting-owner input:focus-visible+span{outline:2px solid var(--brand-primary);outline-offset:3px}.meeting-plan:disabled .meeting-owner label{cursor:default;opacity:.65}@media(prefers-reduced-motion:reduce){.meeting-owner span{transition:none}}
</style>
