<script setup lang="ts">
import { ChevronDown, Plus, X } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import BaseLocationPicker from '~/components/ui/BaseLocationPicker.vue'
import MeetingChoice from './MeetingChoice.vue'
import { choiceFields, defaultMeetingPlan, isOptionField, meetingOptions, MAX_MEETING_OPTIONS, meetingPlanError, type ChoiceKey, type ChoiceOwner, type OptionField, type ScenarioCustomization } from '#shared/utils/recipient-flow'

const model = defineModel<ScenarioCustomization>({ required: true })
defineProps<{ disabled?: boolean }>()
const plan = computed(() => model.value.meeting ?? defaultMeetingPlan())
if (model.value.meeting) {
  for (const field of ['food', 'drinks', 'activity'] as const) model.value.options[field] ??= [...meetingOptions[field]]
}
function ensurePlan() {
  model.value.meeting ??= defaultMeetingPlan()
  return model.value.meeting
}
function owner(field: ChoiceKey, value: ChoiceOwner) {
  const current = ensurePlan()
  current.owners[field] = value
  if (value !== 'recipient' && field === 'date') current.date_options = []
  if (value !== 'recipient' && field === 'time') current.time_options = []
  if (value !== 'author') {
    current.values[field] = undefined
    if (field === 'place') current.location = null
  }
}
function setValue(field: ChoiceKey, value: string | undefined) {
  const current = ensurePlan()
  current.values[field] = value || undefined
}
const ownerChoices: { value: ChoiceOwner, label: string }[] = [
  { value: 'author', label: 'Я' }, { value: 'recipient', label: 'Получатель' }, { value: 'omitted', label: 'Пропустить' },
]
const optionLimit = computed(() => model.value.meeting ? MAX_MEETING_OPTIONS : 6)
function canAddOption(field: OptionField) {
  const options = model.value.options[field] ?? []
  return options.length < optionLimit.value && options.every(item => item.trim())
}
function addOption(field: OptionField) {
  if (canAddOption(field)) model.value.options[field] = [...(model.value.options[field] ?? []), '']
}
function updateOption(field: OptionField, index: number, event: Event) {
  const input = event.target as HTMLInputElement
  const options = model.value.options[field]
  if (!options) return
  if (!input.value.trim() && options.some((item, i) => i !== index && !item.trim())) {
    input.value = options[index] ?? ''
    return
  }
  options[index] = input.value
}
function addPreset(field: OptionField, value: string) {
  const options = model.value.options[field] ?? []
  if (options.length < optionLimit.value && !options.some(item => item.trim().toLowerCase() === value.toLowerCase())) model.value.options[field] = [...options, value]
}
function availablePresets(field: OptionField) {
  return meetingOptions[field].filter(value => !(model.value.options[field] ?? []).some(item => item.trim().toLowerCase() === value.toLowerCase()))
}
function removeOption(field: OptionField, index: number) {
  model.value.options[field]?.splice(index, 1)
}
function temporalOptions(field: 'date' | 'time') {
  return plan.value[field === 'date' ? 'date_options' : 'time_options'] ?? []
}
function setTemporal(field: 'date' | 'time', index: number, value: string | undefined) {
  const current = ensurePlan()
  const key = field === 'date' ? 'date_options' : 'time_options'
  const values = [...(current[key] ?? [])]
  values[index] = value ?? ''
  current[key] = values
}
function removeTemporal(field: 'date' | 'time', index: number) {
  const current = ensurePlan()
  const key = field === 'date' ? 'date_options' : 'time_options'
  current[key] = temporalOptions(field).filter((_, i) => i !== index)
}
const issue = computed(() => meetingPlanError(model.value.meeting))
</script>
<template>
  <fieldset class="meeting-plan" :disabled="disabled">
    <legend>Детали встречи</legend>
    <p class="meeting-hint">Для каждого пункта выбери, кто его заполнит. Лишние пункты можно пропустить.</p>
    <BaseSwitch :model-value="!!plan.negotiate" label="Согласовать встречу вместе" :disabled="disabled" @update:model-value="ensurePlan().negotiate = $event" />
    <p v-if="plan.negotiate" class="meeting-hint">После ответа можно предложить другие дату, время и место. Встреча согласована только после подтверждения второй стороной.</p>
    <div v-for="field in choiceFields" :key="field.id" class="meeting-field">
      <div class="meeting-heading">
        <strong>{{ field.label }}</strong>
        <BaseSegmented :model-value="plan.owners[field.id] ?? 'recipient'" :options="ownerChoices" :label="'Кто выбирает: ' + field.label" class="meeting-owner" compact role="radiogroup" @update:model-value="owner(field.id, $event)" />
      </div>
      <template v-if="plan.owners[field.id] === 'author'">
        <BaseTemporalPicker v-if="field.type === 'date' || field.type === 'time'" :model-value="plan.values[field.id]" :mode="field.type" :label="field.label" hide-label :related-date="field.type === 'time' ? plan.values.date : undefined" preserve-existing @update:model-value="setValue(field.id, $event)" />
        <BaseLocationPicker v-else-if="field.id === 'place'" :model-value="plan.values.place" :location="plan.location" :label="field.label" hide-label :placeholder="field.placeholder" :suggestions="model.options.place" @update:model-value="setValue('place', $event)" @update:location="ensurePlan().location = $event" />
        <MeetingChoice v-else-if="field.id === 'food' || field.id === 'drinks' || field.id === 'activity'" :field="field.id" :label="field.label" hide-label :placeholder="field.placeholder" :model-value="plan.values[field.id]" :options="model.options[field.id]" @update:model-value="setValue(field.id, $event)" />
      </template>
      <details v-if="(field.id === 'date' || field.id === 'time') && (plan.owners[field.id] ?? 'recipient') === 'recipient'" class="meeting-list">
        <summary>{{ field.label }} — свои варианты <ChevronDown :size="17" aria-hidden="true" /></summary>
        <p class="meeting-hint">До 7 вариантов; получатель также может указать свой.</p>
        <div v-for="(value, index) in temporalOptions(field.id)" :key="index" class="meeting-list-row">
          <BaseTemporalPicker :model-value="value" :mode="field.id" :label="field.label + ' — вариант ' + (index + 1)" preserve-existing @update:model-value="setTemporal(field.id as 'date' | 'time', index, $event)" />
          <BaseButton icon-only variant="secondary" :aria-label="'Удалить вариант ' + (index + 1)" @click="removeTemporal(field.id as 'date' | 'time', index)"><X :size="16" aria-hidden="true" /></BaseButton>
        </div>
        <BaseButton variant="secondary" :disabled="temporalOptions(field.id).length >= 7 || temporalOptions(field.id).some(value => !value)" block @click="setTemporal(field.id, temporalOptions(field.id).length, '')">Добавить вариант</BaseButton>
      </details>
      <details v-if="plan.owners[field.id] !== 'omitted' && isOptionField(field.id)" class="meeting-list">
        <summary>{{ field.label }} — свои варианты <ChevronDown :size="17" aria-hidden="true" /></summary>
        <p class="meeting-hint">{{ field.id === 'place' ? 'Можно предложить несколько мест.' : 'Готовые варианты можно изменить или удалить. Получатель также может ввести свой ответ.' }}</p>
        <div v-if="availablePresets(field.id).length" class="meeting-presets">
          <button v-for="preset in availablePresets(field.id)" :key="preset" type="button" :disabled="(model.options[field.id]?.length ?? 0) >= optionLimit" @click="addPreset(field.id, preset)"><Plus :size="13" aria-hidden="true" />{{ preset }}</button>
        </div>
        <div v-for="(_, index) in model.options[field.id] ?? []" :key="index" class="meeting-list-row">
          <input :value="model.options[field.id]![index]" class="ui-input" placeholder="Введите вариант" maxlength="120" :aria-label="field.label + ' — вариант ' + (index + 1)" @input="updateOption(field.id, index, $event)">
          <button type="button" class="ui-button ui-button--secondary" :aria-label="'Удалить вариант ' + (index + 1)" @click="removeOption(field.id, index)"><X :size="16" aria-hidden="true" /></button>
        </div>
        <button type="button" class="ui-button ui-button--secondary" :disabled="!canAddOption(field.id)" @click="addOption(field.id)">Добавить вариант</button>
        <p v-if="model.options[field.id]?.some(item => !item.trim())" class="meeting-hint">Заполните пустой вариант, чтобы добавить ещё один.</p>
      </details>
    </div>
    <p v-if="issue" class="meeting-hint" role="status">{{ issue }}</p>
  </fieldset>
</template>
<style scoped>
.meeting-plan{display:grid;gap:9px;min-width:0;margin:10px 0;padding:0;border:0}.meeting-plan legend{font-size:1.15rem;font-weight:800;margin-bottom:6px}.meeting-hint{font-size:.84rem;color:var(--muted,#776673);line-height:1.4}.meeting-field{display:grid;gap:9px;padding:10px 0;border-bottom:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 12%,transparent)}.meeting-heading{display:grid;grid-template-columns:minmax(0,1fr);align-items:start;gap:8px;min-width:0}.meeting-heading strong{font-size:.94rem;line-height:1.35}
.meeting-field:last-of-type{border-bottom:0}
.meeting-list summary { display:flex;align-items:center;justify-content:space-between;gap:8px;list-style:none;cursor:pointer;color:var(--brand-primary);font-size:.85rem;padding:8px 0; }
.meeting-list summary::-webkit-details-marker{display:none}
.meeting-list summary svg{transition:transform .18s ease}
.meeting-list[open] summary svg{transform:rotate(180deg)}
.meeting-presets{display:flex;flex-wrap:wrap;gap:6px;margin-block:8px}
.meeting-presets button{display:inline-flex;align-items:center;gap:4px;padding:5px 9px;border:1px solid color-mix(in srgb,var(--brand-primary) 18%,transparent);border-radius:999px;background:transparent;color:var(--brand-primary);font-size:.8rem;cursor:pointer}
.meeting-presets button:disabled{opacity:.4;cursor:default}
.meeting-heading .meeting-owner{width:100%;max-width:none;min-width:0;margin:0;box-sizing:border-box}.meeting-field{min-width:0;padding:9px 0;gap:8px}
@media(prefers-reduced-motion:reduce){.meeting-list summary svg{transition:none}}
.meeting-list-row { display: flex; gap: .5rem; margin-block: .5rem; }
.meeting-list-row input { min-width: 0; flex: 1; }
.meeting-list > button { width: 100%; margin-top: .5rem; justify-content: center; }
.meeting-list-row > :first-child{flex:1;min-width:0}.meeting-list-row{align-items:center}
</style>
