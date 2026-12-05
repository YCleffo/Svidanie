<script setup lang="ts">
const checked = defineModel<boolean>({ required: true })
withDefaults(defineProps<{ label: string, description?: string, disabled?: boolean, semanticRole?: 'switch' | 'checkbox' }>(), { description: undefined, disabled: false, semanticRole: 'switch' })
const id = useId()
</script>

<template>
  <label class="switch-row" :for="id" :data-disabled="disabled || undefined">
    <span class="switch-copy"><strong :id="id + '-label'">{{ label }}</strong><small v-if="description" :id="id + '-description'">{{ description }}</small></span>
    <input :id="id" v-model="checked" type="checkbox" :role="semanticRole" class="switch-input" :disabled="disabled" :aria-labelledby="id + '-label'" :aria-describedby="description ? id + '-description' : undefined">
    <span class="switch-track" aria-hidden="true"><span /></span>
  </label>
</template>
