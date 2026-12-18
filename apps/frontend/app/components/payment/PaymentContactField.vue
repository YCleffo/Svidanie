<script setup lang="ts">
import BaseField from '~/components/ui/BaseField.vue'

const value = defineModel<string>({ required: true })
withDefaults(defineProps<{ error?: string }>(), { error: '' })
</script>

<template>
  <BaseField
    v-model="value"
    label="Email или телефон для чека"
    placeholder="name@example.com или +7 900 000-00-00"
    hint="Нужен для фискального чека по 54-ФЗ при боевой оплате. Чек отправит ЮKassa после подтверждения платежа."
    :max-length="254"
    :error="error"
  />
</template>