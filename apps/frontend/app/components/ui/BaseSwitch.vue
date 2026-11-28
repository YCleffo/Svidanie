<script setup lang="ts">
const checked = defineModel<boolean>({ required: true })
defineProps<{ label: string, description?: string, disabled?: boolean }>()
const id = useId()
</script>

<template>
  <label class="switch-row" :for="id">
    <span class="switch-copy"><strong>{{ label }}</strong><small v-if="description">{{ description }}</small></span>
    <input :id="id" v-model="checked" type="checkbox" role="switch" class="switch-input" :disabled="disabled">
    <span class="switch-track" aria-hidden="true"><span /></span>
  </label>
</template>
