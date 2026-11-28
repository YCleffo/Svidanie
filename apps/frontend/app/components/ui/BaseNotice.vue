<script setup lang="ts">
import { CheckCircle, CircleAlert, Info, X } from '@lucide/vue'

const props = withDefaults(defineProps<{ kind?: 'success' | 'error' | 'info', dismissible?: boolean }>(), { kind: 'info', dismissible: false })
const emit = defineEmits<{ dismiss: [] }>()
const icon = computed(() => ({ success: CheckCircle, error: CircleAlert, info: Info })[props.kind])
</script>

<template>
  <div class="ui-notice" :data-kind="kind" :role="kind === 'error' ? 'alert' : 'status'">
    <component :is="icon" :size="20" aria-hidden="true" />
    <div class="notice-copy"><slot /></div>
    <button v-if="dismissible" type="button" class="icon-button" aria-label="Скрыть уведомление" @click="emit('dismiss')"><X :size="16" aria-hidden="true" /></button>
  </div>
</template>
