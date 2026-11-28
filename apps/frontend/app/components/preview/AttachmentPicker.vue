<script setup lang="ts">
import type { InvitationMedia } from '#shared/types/invitations'
const props = withDefaults(defineProps<{ assets: InvitationMedia[], max?: number, disabled?: boolean }>(), { max: 5, disabled: false })
const model = defineModel<string[]>({ required: true })
const labels = { image: 'Фото', audio: 'Аудио', video: 'Видео' }
function toggle(id: string) {
  if (props.disabled) return
  if (model.value.includes(id)) model.value = model.value.filter(item => item !== id)
  else if (model.value.length < props.max) model.value = [...model.value, id]
}
function move(id: string, direction: number) {
  const list = [...model.value]
  const index = list.indexOf(id)
  const target = index + direction
  if (props.disabled || index < 0 || target < 0 || target >= list.length) return
  const other = list[target]!
  list[target] = id; list[index] = other; model.value = list
}
</script>
<template>
  <fieldset v-if="assets.length" class="editor-content" :disabled="disabled">
    <legend>Файлы из медиатеки ({{ model.length }}/{{ max }})</legend>
    <label v-for="asset in assets" :key="asset.id" class="scenario-option">
      <input type="checkbox" :checked="model.includes(asset.id)" :disabled="!model.includes(asset.id) && model.length >= max" @change="toggle(asset.id)">
      <span>{{ labels[asset.kind] }} · {{ asset.id.slice(0, 8) }}</span>
    </label>
    <ol v-if="model.length" class="editor-content">
      <li v-for="(id, index) in model" :key="id">
        {{ index + 1 }}. {{ id.slice(0, 8) }}
        <button type="button" :disabled="index === 0" :aria-label="'Выше ' + id.slice(0, 8)" @click="move(id, -1)">↑</button>
        <button type="button" :disabled="index === model.length - 1" :aria-label="'Ниже ' + id.slice(0, 8)" @click="move(id, 1)">↓</button>
      </li>
    </ol>
  </fieldset>
</template>
