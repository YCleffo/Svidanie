<script setup lang="ts">
withDefaults(defineProps<{
  variant?: 'primary' | 'secondary' | 'ghost'
  type?: 'button' | 'submit'
  disabled?: boolean
}>(), { variant: 'primary', type: 'button', disabled: false })
</script>

<template>
  <button class="ui-button" :class="'ui-button--' + variant" :type="type" :disabled="disabled">
    <slot />
  </button>
</template>
