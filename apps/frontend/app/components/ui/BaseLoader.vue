<script setup lang="ts">
withDefaults(defineProps<{ label?: string }>(), { label: 'Загрузка' })
</script>

<template>
  <div class="ui-loader" role="status"><span class="loader-ring" aria-hidden="true" /><span>{{ label }}</span></div>
</template>
