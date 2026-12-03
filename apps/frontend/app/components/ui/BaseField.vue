<script setup lang="ts">
const value = defineModel<string>({ required: true })
const props = withDefaults(defineProps<{
  label: string
  placeholder?: string
  multiline?: boolean
  maxLength?: number
  disabled?: boolean
  readonly?: boolean
  required?: boolean
  hint?: string
  error?: string
  autocomplete?: string
}>(), { placeholder: '', multiline: false, maxLength: 120, hint: '', error: '', autocomplete: undefined })
const id = useId()
const descriptionIds = computed(() => [id + '-count', props.hint && id + '-hint', props.error && id + '-error'].filter(Boolean).join(' '))
</script>

<template>
  <div class="field">
    <label :for="id" class="field-label">{{ label }}</label>
    <textarea v-if="multiline" :id="id" v-model="value" class="ui-input" :placeholder="placeholder" :maxlength="maxLength" :disabled="disabled" :readonly="readonly" :required="required" :autocomplete="autocomplete" :aria-invalid="!!error || undefined" :aria-describedby="descriptionIds" rows="4" />
    <input v-else :id="id" v-model="value" class="ui-input" :placeholder="placeholder" :maxlength="maxLength" :disabled="disabled" :readonly="readonly" :required="required" :autocomplete="autocomplete" :aria-invalid="!!error || undefined" :aria-describedby="descriptionIds">
    <span v-if="hint" :id="id + '-hint'" class="field-hint">{{ hint }}</span>
    <span v-if="error" :id="id + '-error'" class="field-error" role="alert">{{ error }}</span>
    <span :id="id + '-count'" class="field-count">{{ value.length }} / {{ maxLength }}</span>
  </div>
</template>
