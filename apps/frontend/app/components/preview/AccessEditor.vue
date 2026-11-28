<script setup lang="ts">
const opensAt = defineModel<string>('opensAt', { required: true })
const pin = defineModel<string>('pin', { required: true })
const removePin = defineModel<boolean>('removePin', { required: true })
defineProps<{ existingPin?: boolean }>()
</script>
<template>
  <fieldset class="editor-content">
    <legend>Доступ к открытке</legend>
    <label class="field">Открыть не раньше (ваше местное время)
      <input v-model="opensAt" type="datetime-local" class="ui-input">
    </label>
    <button v-if="opensAt" type="button" class="back-link" @click="opensAt = ''">Открывать сразу</button>
    <label v-if="existingPin" class="field"><span><input v-model="removePin" type="checkbox"> Удалить текущий PIN-код</span></label>
    <label v-if="!removePin" class="field">{{ existingPin ? 'Новый PIN-код (оставьте пустым, чтобы сохранить текущий)' : 'PIN-код (необязательно)' }}
      <input v-model="pin" type="password" inputmode="numeric" autocomplete="new-password" maxlength="6" pattern="[0-9]{6}" class="ui-input" placeholder="6 цифр">
    </label>
    <p class="demo-note">Если зададите PIN-код, передайте его получателю отдельно от ссылки.</p>
  </fieldset>
</template>
