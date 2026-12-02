<script setup lang="ts">
import { Check, ChevronDown } from '@lucide/vue'
import { computed, ref } from 'vue'
import { meetingOptions, type OptionField } from '#shared/utils/recipient-flow'
const props = defineProps<{ field: OptionField, label: string, placeholder: string, options?: string[], modelValue?: string, legacy?: boolean, hideLabel?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const choices = computed(() => {
  const options = props.options?.map(item => item.trim()).filter(Boolean)
  return [...new Set(options ?? (props.legacy ? [] : meetingOptions[props.field]))]
})
const expanded = ref(false)
const input = ref<HTMLInputElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const listId = useId()
const inputId = useId()
function select(value: string) {
  emit('update:modelValue', value)
  expanded.value = false
  input.value?.focus()
}
function close(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) expanded.value = false
}
function escape(event: KeyboardEvent) {
  if (!expanded.value) return
  event.preventDefault()
  expanded.value = false
  trigger.value?.focus()
}
function clickInput() {
  expanded.value = Boolean(props.legacy && choices.value.length)
}
function type(event: Event) {
  expanded.value = false
  emit('update:modelValue', (event.target as HTMLInputElement).value)
}
</script>
<template>
  <div class="meeting-choice" role="group" :aria-label="'Выбор: ' + label" @focusout="close" @keydown.esc="escape">
    <label class="field-label" :class="{ 'sr-only': hideLabel }" :for="inputId">{{ label }}</label>
    <div class="meeting-combo">
      <input :id="inputId" ref="input" class="ui-input" :class="{ 'has-options': choices.length }" :readonly="legacy && choices.length > 0" :value="modelValue ?? ''" :placeholder="placeholder || 'Ввести свой вариант'" maxlength="120" @input="type" @click="clickInput">
      <button v-if="choices.length" ref="trigger" type="button" class="meeting-trigger" :aria-label="'Варианты: ' + label" :aria-expanded="expanded" :aria-controls="listId" @click="expanded = !expanded">
        <ChevronDown :size="19" :stroke-width="1.8" :class="{ rotated: expanded }" aria-hidden="true" />
      </button>
    </div>
    <div v-if="expanded" :id="listId" class="meeting-options" role="group" :aria-label="'Готовые варианты: ' + label">
      <button v-for="value in choices" :key="value" type="button" :aria-pressed="modelValue === value" @click="select(value)">{{ value }}<Check v-if="modelValue === value" :size="16" aria-hidden="true" /></button>
      <button type="button" @click="select('')">{{ legacy ? 'Не выбирать' : 'Свой вариант' }}</button>
    </div>
  </div>
</template>
<style scoped>
.meeting-choice{display:grid;gap:6px;text-align:left;min-width:0}
.meeting-combo{position:relative;min-width:0}
.meeting-combo input{width:100%;min-width:0}
.meeting-combo input.has-options{padding-inline-end:46px}
.meeting-trigger{position:absolute;inset-inline-end:3px;top:3px;bottom:3px;width:40px;display:grid;place-items:center;border:0;background:transparent;color:var(--brand-primary,#a8295e);cursor:pointer;border-radius:9px}
.meeting-trigger svg{transition:transform .18s ease}
.meeting-trigger .rotated{transform:rotate(180deg)}
.meeting-options{display:grid;gap:2px;padding:5px;border:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 18%,transparent);border-radius:12px;background:var(--surface,#fff);max-height:240px;overflow-y:auto}
.meeting-options button{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:9px 11px;border:0;border-radius:8px;text-align:left;color:inherit;background:transparent;cursor:pointer;font-size:.9rem}
.meeting-options button:hover,.meeting-options button[aria-pressed=true]{background:color-mix(in srgb,var(--brand-primary,#a8295e) 10%,transparent)}
.meeting-options button[aria-pressed=true],.meeting-options button:last-child{color:var(--brand-primary,#a8295e)}
.meeting-trigger:focus-visible,.meeting-options button:focus-visible{outline:2px solid var(--brand-primary,#a8295e);outline-offset:-2px}
@media(prefers-reduced-motion:reduce){.meeting-trigger svg{transition:none}}
</style>
