<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { meetingOptions, type OptionField } from '#shared/utils/recipient-flow'
const props = defineProps<{ field: OptionField, label: string, placeholder: string, options?: string[], modelValue?: string, legacy?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const choices = computed(() => props.options?.map(item => item.trim()).filter(Boolean).length ? props.options!.map(item => item.trim()).filter(Boolean) : props.legacy ? [] : meetingOptions[props.field])
const custom = ref(!!props.modelValue && !choices.value.includes(props.modelValue))
watch([() => props.modelValue, choices], ([value]) => { if (value && !choices.value.includes(value)) custom.value = true })
function select(value: string) { custom.value = false; emit('update:modelValue', props.modelValue === value ? '' : value) }
function toggleCustom() { custom.value = !custom.value; emit('update:modelValue', '') }
</script>
<template>
  <div class="meeting-choice">
    <span class="field-label">{{ label }}</span>
    <template v-if="choices.length">
      <div v-if="!custom" class="meeting-options" role="group" :aria-label="label">
        <button v-for="value in choices" :key="value" type="button" :aria-pressed="modelValue === value" @click="select(value)">{{ value }}</button>
        <button v-if="!legacy" type="button" class="meeting-custom" @click="toggleCustom">Свой вариант +</button>
      </div>
      <template v-else>
        <input class="ui-input" :aria-label="label" :value="modelValue ?? ''" :placeholder="placeholder" maxlength="120" @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)">
        <button type="button" class="meeting-return" @click="toggleCustom">← К готовым вариантам</button>
      </template>
    </template>
    <input v-else class="ui-input" :aria-label="label" :value="modelValue ?? ''" :placeholder="placeholder" maxlength="120" @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)">
  </div>
</template>
<style scoped>
.meeting-choice{display:grid;gap:8px;text-align:left}.meeting-options{display:flex;gap:7px;flex-wrap:wrap}.meeting-options button{font-size:.85rem;border:1px solid color-mix(in srgb,var(--brand-primary,#a8295e) 22%,transparent);padding:7px 11px;border-radius:999px;background:transparent;color:inherit;cursor:pointer;transition:background .15s,color .15s}.meeting-options button[aria-pressed=true]{background:var(--brand-primary,#a8295e);color:var(--brand-foreground,#fff);border-color:transparent}.meeting-options button:focus-visible,.meeting-return:focus-visible{outline:2px solid var(--brand-primary);outline-offset:2px}.meeting-custom,.meeting-return{color:var(--brand-primary,#a8295e);font-weight:700}.meeting-return{justify-self:start;font-size:.8rem;cursor:pointer}@media(prefers-reduced-motion:reduce){.meeting-options button{transition:none}}
</style>
