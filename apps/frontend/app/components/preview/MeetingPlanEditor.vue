<script setup lang="ts">
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import BaseLocationPicker from '~/components/ui/BaseLocationPicker.vue'
import MeetingChoice from './MeetingChoice.vue'
import { choiceFields, defaultMeetingPlan, isOptionField, meetingPlanError, type ChoiceKey, type ChoiceOwner, type OptionField, type ScenarioCustomization } from '#shared/utils/recipient-flow'

const model = defineModel<ScenarioCustomization>({ required: true })
defineProps<{ disabled?: boolean }>()
const plan = computed(() => model.value.meeting ?? defaultMeetingPlan())
function ensurePlan() {
  model.value.meeting ??= defaultMeetingPlan()
  return model.value.meeting
}
function owner(field: ChoiceKey, value: ChoiceOwner) {
  const current = ensurePlan()
  current.owners[field] = value
  if (value !== 'author') {
    current.values[field] = undefined
    if (field === 'place') current.location = null
  }
}
function setValue(field: ChoiceKey, value: string | undefined) {
  const current = ensurePlan()
  current.values[field] = value || undefined
}
const ownerChoices: { id: ChoiceOwner, label: string }[] = [
  { id: 'author', label: 'Я' }, { id: 'recipient', label: 'Получатель' }, { id: 'omitted', label: 'Пропустить' },
]
function addOption(field: OptionField) {
  const options = model.value.options[field] ?? []
  if (options.length < 6) model.value.options[field] = [...options, '']
}
function removeOption(field: OptionField, index: number) {
  model.value.options[field]?.splice(index, 1)
}
const groupId = useId()
const issue = computed(() => meetingPlanError(model.value.meeting))
</script>
<template>
  <fieldset class="meeting-plan" :disabled="disabled">
    <legend>Детали встречи</legend>
    <p class="meeting-hint">Для каждого пункта выбери, кто его заполнит. Лишние пункты можно пропустить.</p>
    <div v-for="field in choiceFields" :key="field.id" class="meeting-field">
      <div class="meeting-heading">
        <strong>{{ field.label }}</strong>
        <div class="meeting-owner" role="radiogroup" :aria-label="'Кто выбирает: ' + field.label">
          <label v-for="who in ownerChoices" :key="who.id">
            <input type="radio" :name="'meeting-owner-' + field.id + '-' + groupId" :value="who.id" :checked="(plan.owners[field.id] ?? 'recipient') === who.id" @change="owner(field.id, who.id)">
            <span>{{ who.label }}</span>
          </label>
        </div>
      </div>
      <template v-if="plan.owners[field.id] === 'author'">
        <BaseTemporalPicker v-if="field.type === 'date' || field.type === 'time'" :model-value="plan.values[field.id]" :mode="field.type" :label="field.label" :related-date="field.type === 'time' ? plan.values.date : undefined" preserve-existing @update:model-value="setValue(field.id, $event)" />
        <BaseLocationPicker v-else-if="field.id === 'place'" :model-value="plan.values.place" :location="plan.location" :label="field.label" :placeholder="field.placeholder" :suggestions="model.options.place" @update:model-value="setValue('place', $event)" @update:location="ensurePlan().location = $event" />
        <MeetingChoice v-else-if="field.id === 'food' || field.id === 'drinks' || field.id === 'activity'" :field="field.id" :label="field.label" :placeholder="field.placeholder" :model-value="plan.values[field.id]" :options="model.options[field.id]" @update:model-value="setValue(field.id, $event)" />
      </template>
      <details v-if="plan.owners[field.id] !== 'omitted' && isOptionField(field.id)" class="meeting-list">
        <summary>{{ field.label }} — свои варианты</summary>
        <div v-for="(_, index) in model.options[field.id] ?? []" :key="index" class="meeting-list-row">
          <input v-model="model.options[field.id]![index]" class="ui-input" maxlength="120" :aria-label="field.label + ' — вариант ' + (index + 1)">
          <button type="button" class="ui-button ui-button--secondary" :aria-label="'Удалить вариант ' + (index + 1)" @click="removeOption(field.id, index)">−</button>
        </div>
        <button type="button" class="ui-button ui-button--secondary" :disabled="(model.options[field.id]?.length ?? 0) >= 6" @click="addOption(field.id)">Добавить вариант</button>
      </details>
    </div>
    <p v-if="issue" class="meeting-hint" role="status">{{ issue }}</p>
  </fieldset>
</template>
<style scoped>
.meeting-plan{display:grid;gap:9px;min-width:0;margin:10px 0;padding:0;border:0}.meeting-plan legend{font-size:1.15rem;font-weight:800;margin-bottom:6px}.meeting-hint{font-size:.84rem;color:var(--muted,#776673);line-height:1.4}.meeting-field{display:grid;gap:9px;padding:10px 0;border-bottom:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 12%,transparent)}.meeting-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}.meeting-heading strong{font-size:.94rem}.meeting-owner{display:inline-flex;gap:2px;padding:3px;border-radius:999px;background:color-mix(in srgb,var(--brand-primary,#a8295e) 8%,transparent);font-size:.74rem}.meeting-owner label{position:relative;cursor:pointer}.meeting-owner input{position:absolute;opacity:0;width:1px;height:1px}.meeting-owner span{display:flex;align-items:center;gap:5px;padding:5px 9px;border-radius:999px;white-space:nowrap;transition:background .16s,color .16s}.meeting-owner input:checked+span{background:var(--brand-primary,#a8295e);color:var(--brand-foreground,#fff)}.meeting-owner input:focus-visible+span{outline:2px solid var(--brand-primary);outline-offset:3px}.meeting-plan:disabled .meeting-owner label{cursor:default;opacity:.65}@media(prefers-reduced-motion:reduce){.meeting-owner span{transition:none}}
.meeting-list summary { cursor: pointer; color: var(--brand-primary); font-size: .85rem; }
.meeting-list-row { display: flex; gap: .5rem; margin-block: .5rem; }
.meeting-list-row input { min-width: 0; flex: 1; }
.meeting-list > button { margin-top: .5rem; }
</style>
