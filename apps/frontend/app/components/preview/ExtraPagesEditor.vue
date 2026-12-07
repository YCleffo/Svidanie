<script setup lang="ts">
import { ArrowDown, ArrowUp, Plus, Trash2 } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseField from '~/components/ui/BaseField.vue'
import type { ScenarioCustomization } from '#shared/utils/recipient-flow'
const model = defineModel<ScenarioCustomization>({ required: true })
defineProps<{ disabled?: boolean }>()
const pages = computed(() => model.value.pages ?? [])
function add() {
  if (pages.value.length >= 5) return
  model.value.pages = [...pages.value, { title: '', message: '' }]
}
function remove(index: number) { model.value.pages = pages.value.filter((_, i) => i !== index) }
function move(index: number, direction: number) {
  const other = index + direction
  if (other < 0 || other >= pages.value.length) return
  const next = [...pages.value]
  const current = next[index]!
  next[index] = next[other]!
  next[other] = current
  model.value.pages = next
}
</script>
<template>
  <section class="editor-content">
    <h2>Дополнительные страницы</h2>
    <p class="demo-note">До пяти страниц после основного послания. Получатель листает их по порядку. Пустые страницы не сохраняются.</p>
    <fieldset v-for="(page, index) in pages" :key="index" class="extra-page-editor" :disabled="disabled">
      <legend>Страница {{ index + 2 }}</legend>
      <BaseField v-model="page.title" label="Заголовок" placeholder="Например, наша история" :max-length="80" />
      <BaseField v-model="page.message" label="Текст страницы" placeholder="Продолжение послания…" multiline :max-length="500" />
      <div class="extra-page-actions">
        <BaseButton icon-only variant="secondary" :disabled="disabled || index === 0" title="Переместить выше" :aria-label="'Переместить страницу ' + (index + 2) + ' выше'" @click="move(index, -1)"><ArrowUp :size="17" aria-hidden="true" /></BaseButton>
        <BaseButton icon-only variant="secondary" :disabled="disabled || index === pages.length - 1" title="Переместить ниже" :aria-label="'Переместить страницу ' + (index + 2) + ' ниже'" @click="move(index, 1)"><ArrowDown :size="17" aria-hidden="true" /></BaseButton>
        <BaseButton icon-only variant="secondary" :disabled="disabled" title="Удалить страницу" :aria-label="'Удалить страницу ' + (index + 2)" @click="remove(index)"><Trash2 :size="17" aria-hidden="true" /></BaseButton>
      </div>
    </fieldset>
    <BaseButton v-if="pages.length < 5" variant="secondary" :disabled="disabled" block @click="add"><Plus :size="17" aria-hidden="true" />Добавить страницу</BaseButton>
  </section>
</template>
<style scoped>
.extra-page-editor{display:grid;gap:12px;border:0;border-bottom:1px solid var(--line);padding:0 0 16px;min-width:0;margin:0}
.extra-page-editor:last-of-type{border-bottom:0}
.extra-page-editor legend{font-weight:700;margin-bottom:8px}
.extra-page-actions{display:flex;justify-content:flex-end;gap:8px}
</style>
