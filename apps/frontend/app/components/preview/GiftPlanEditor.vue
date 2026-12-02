<script setup lang="ts">
import BaseField from '~/components/ui/BaseField.vue'
import { giftProfiles, type GiftPlan } from '#shared/utils/recipient-flow'

const gift = defineModel<GiftPlan>({ required: true })
defineProps<{ disabled?: boolean }>()
</script>

<template>
  <fieldset class="gift-plan editor-content" :disabled="disabled">
    <legend>{{ giftProfiles[gift.kind].heading }}</legend>
    <BaseField v-model="gift.surprise" label="Что ждёт получателя" placeholder="Например, билеты на концерт" :max-length="240" multiline />
    <BaseField v-model="gift.handover" label="Когда ждать подарок" placeholder="Например, сегодня в 19:00" :max-length="120" />
    <p class="demo-note">Можно оставить поля пустыми. Получатель сможет выбрать идею для подарка и написать ответ.</p>
  </fieldset>
</template>

<style scoped>
.gift-plan { min-width: 0; padding: 0; border: 0; }
.gift-plan legend { margin-bottom: .75rem; font-size: 1.1rem; font-weight: 800; }
</style>
