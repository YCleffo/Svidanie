<script setup lang="ts">
import type { ScenarioSettings } from '#shared/utils/recipient-flow'
defineProps<{ settings: ScenarioSettings }>()
</script>
<template>
  <p v-if="settings.mode === 'invitation'">Все детали встречи выбирает получатель после согласия.</p>
  <p v-else>Получатель увидит поздравление и вложения.</p>
</template>
