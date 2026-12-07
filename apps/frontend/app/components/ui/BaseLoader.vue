<script setup lang="ts">
withDefaults(defineProps<{ label?: string, iconOnly?: boolean }>(), { label: 'Загрузка' })
</script>

<template>
  <div class="ui-loader" role="status" :aria-label="iconOnly ? label : undefined" :class="{ 'ui-loader--icon': iconOnly }"><span class="loader-ring" aria-hidden="true" /><span v-if="!iconOnly">{{ label }}</span></div>
</template>
