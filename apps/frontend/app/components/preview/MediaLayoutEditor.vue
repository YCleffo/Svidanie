<script setup lang="ts">
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import { mediaKey, type LocalMedia, type MediaLayout, type MediaPlacement } from '#shared/utils/media-preview'
const props = defineProps<{ items: LocalMedia[], disabled?: boolean }>()
const model = defineModel<MediaLayout>({ required: true })
const photoChoices: { value: MediaPlacement | '', label: string }[] = [
  { value: 'above', label: 'Выше' }, { value: 'below', label: 'Ниже' },
  { value: 'background', label: 'Фон' }, { value: 'step', label: 'Отдельно' },
]
const inlineChoices = photoChoices.filter(option => option.value !== 'background')
function set(item: LocalMedia, placement: MediaPlacement | '') {
  if (!placement || (placement === 'background' && item.kind !== 'image')) return
  const key = mediaKey(item)
  const next = { ...model.value }
  if (placement === 'background') for (const id of Object.keys(next)) if (next[id] === 'background') next[id] = 'below'
  next[key] = placement
  model.value = next
}
</script>
<template>
  <fieldset v-if="props.items.length" class="media-layout" :disabled="disabled">
    <legend>Расположение в послании</legend>
    <div v-for="item in props.items" :key="mediaKey(item)" class="media-layout-row">
      <span :title="item.name">{{ item.name }}</span>
      <BaseSegmented :model-value="model[mediaKey(item)] ?? (item.kind === 'audio' ? '' : 'below')" :options="item.kind === 'image' ? photoChoices : inlineChoices" :label="'Расположение: ' + item.name" compact @update:model-value="set(item, $event)" />
      <p v-if="item.kind === 'audio' && !model[mediaKey(item)]">Сейчас доступно во всём сценарии.</p>
      <p v-if="item.kind === 'video' && model[mediaKey(item)] === 'background'">Сохранённое расположение — фон.</p>
    </div>
    <p>«Отдельно» — на своём экране после послания и дополнительных страниц.</p>
  </fieldset>
</template>
<style scoped>
.media-layout{border:0;padding:0;margin:0;min-width:0;display:grid;gap:10px}.media-layout legend{font-weight:700;font-size:.92rem;margin-bottom:6px}.media-layout-row{display:grid;gap:5px;min-width:0}.media-layout-row>span{font-size:.84rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.media-layout p{font-size:.78rem;color:var(--muted)}
</style>
