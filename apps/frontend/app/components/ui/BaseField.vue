<script setup lang="ts">
const value = defineModel<string>({ required: true })
withDefaults(defineProps<{
  label: string
  placeholder?: string
  multiline?: boolean
  maxLength?: number
}>(), { placeholder: '', multiline: false, maxLength: 120 })
const id = useId()
</script>

<template>
  <div class="field">
    <label :for="id" class="field-label">{{ label }}</label>
    <textarea v-if="multiline" :id="id" v-model="value" class="ui-input" :placeholder="placeholder" :maxlength="maxLength" rows="4" />
    <input v-else :id="id" v-model="value" class="ui-input" :placeholder="placeholder" :maxlength="maxLength">
    <span class="field-count">{{ value.length }} / {{ maxLength }}</span>
  </div>
</template>
