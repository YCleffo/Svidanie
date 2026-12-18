<script setup lang="ts">
import BaseField from '~/components/ui/BaseField.vue'

const value = defineModel<string>({ required: true })
withDefaults(defineProps<{ error?: string }>(), { error: '' })
</script>

<template>
  <BaseField
    v-model="value"
    label="Email для чека"
    placeholder="name@example.com"
    hint="Нужен для фискального чека по 54-ФЗ при боевой оплате: ЮKassa отправит чек на этот email после подтверждения платежа."
    :max-length="254"
    :error="error"
  />
</template>