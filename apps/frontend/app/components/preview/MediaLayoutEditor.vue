<script setup lang="ts">
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import { mediaKey, type LocalMedia, type MediaLayout, type MediaPlacement } from '#shared/utils/media-preview'
const props = defineProps<{ items: LocalMedia[], disabled?: boolean }>()
const model = defineModel<MediaLayout>({ required: true })
const visuals = computed(() => props.items.filter(item => item.kind !== 'audio'))
const choices: { value: MediaPlacement, label: string }[] = [
  { value: 'above', label: 'Выше' }, { value: 'below', label: 'Ниже' },
  { value: 'background', label: 'Фон' }, { value: 'step', label: 'Отдельно' },
]
function set(item: LocalMedia, placement: MediaPlacement) {
  const key = mediaKey(item)
  const next = { ...model.value }
  if (placement === 'background') for (const id of Object.keys(next)) if (next[id] === 'background') next[id] = 'below'
  next[key] = placement
  model.value = next
}
</script>
<template>
  <fieldset v-if="visuals.length" class="media-layout" :disabled="disabled">
    <legend>Расположение медиа</legend>
    <div v-for="item in visuals" :key="mediaKey(item)" class="media-layout-row">
      <span :title="item.name">{{ item.name }}</span>
      <BaseSegmented :model-value="model[mediaKey(item)] ?? 'below'" :options="choices" :label="'Расположение: ' + item.name" compact @update:model-value="set(item, $event)" />
    </div>
    <p>Фон заполняет открытку. Отдельно — дополнительный экран после послания.</p>
  </fieldset>
</template>
<style scoped>
.media-layout{border:0;padding:0;margin:0;min-width:0;display:grid;gap:10px}.media-layout legend{font-weight:700;font-size:.92rem;margin-bottom:6px}.media-layout-row{display:grid;gap:5px;min-width:0}.media-layout-row>span{font-size:.84rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.media-layout p{font-size:.78rem;color:var(--muted)}.media-layout :deep(label){min-height:34px}
</style>
