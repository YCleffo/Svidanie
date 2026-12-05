<script setup lang="ts">
withDefaults(defineProps<{
  variant?: 'primary' | 'secondary' | 'ghost'
  type?: 'button' | 'submit'
  disabled?: boolean
  loading?: boolean
  block?: boolean
  iconOnly?: boolean
}>(), { variant: 'primary', type: 'button', disabled: false, loading: false, block: false, iconOnly: false })
</script>

<template>
  <button class="ui-button" :class="['ui-button--' + variant, { 'ui-button--block': block && !iconOnly, 'ui-button--icon': iconOnly }]" :type="type" :disabled="disabled || loading" :aria-busy="loading || undefined">
    <span class="ui-button-content"><slot /></span>
    <span v-if="loading" class="ui-button-spinner" aria-hidden="true" />
  </button>
</template>
