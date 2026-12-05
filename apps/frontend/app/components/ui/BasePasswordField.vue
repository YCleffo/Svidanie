<script setup lang="ts">
import { Eye, EyeOff } from '@lucide/vue'
defineOptions({ inheritAttrs: false })
const value = defineModel<string>({ required: true })
const props = withDefaults(defineProps<{ label: string, placeholder?: string, disabled?: boolean, readonly?: boolean }>(), { placeholder: 'Введите пароль', disabled: false, readonly: false })
const id = useId()
const visible = ref(false)
watch(value, next => { if (!next) visible.value = false })
watch(() => props.disabled, disabled => { if (disabled) visible.value = false })
function concealOnLeave(event: FocusEvent) {
  const root = event.currentTarget as HTMLElement
  if (!(event.relatedTarget instanceof Node) || !root.contains(event.relatedTarget)) visible.value = false
}
</script>

<template>
  <div class="field" @focusout="concealOnLeave">
    <label :for="id" class="field-label">{{ label }}</label>
    <div class="password-control">
      <input v-bind="$attrs" :id="id" v-model="value" class="ui-input" :type="visible ? 'text' : 'password'" :placeholder="placeholder" :disabled="disabled" :readonly="readonly">
      <button type="button" class="password-visibility" :disabled="disabled" :aria-label="visible ? 'Скрыть ' + label.toLocaleLowerCase('ru') : 'Показать ' + label.toLocaleLowerCase('ru')" :title="visible ? 'Скрыть' : 'Показать'" :aria-controls="id" @click="visible = !visible">
        <EyeOff v-if="visible" :size="19" aria-hidden="true" />
        <Eye v-else :size="19" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
