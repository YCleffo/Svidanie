<script setup lang="ts">
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
const opensAt = defineModel<string>('opensAt', { required: true })
const pin = defineModel<string>('pin', { required: true })
const removePin = defineModel<boolean>('removePin', { required: true })
defineProps<{ existingPin?: boolean }>()
</script>
<template>
  <fieldset class="editor-content">
    <legend>Доступ к открытке</legend>
    <BaseTemporalPicker v-model="opensAt" mode="datetime-local" preserve-existing label="Открыть не раньше (ваше местное время)" />
    <button v-if="opensAt" type="button" class="back-link" @click="opensAt = ''">Открывать сразу</button>
    <BaseSwitch v-if="existingPin" v-model="removePin" label="Удалить текущий PIN-код" />
    <BasePasswordField v-if="!removePin" v-model="pin" :label="existingPin ? 'Новый PIN-код (оставьте пустым, чтобы сохранить текущий)' : 'PIN-код (необязательно)'" inputmode="numeric" autocomplete="new-password" maxlength="6" pattern="[0-9]{6}" placeholder="6 цифр" />
    <p class="demo-note">Если зададите PIN-код, передайте его получателю отдельно от ссылки.</p>
  </fieldset>
</template>
