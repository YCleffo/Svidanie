<script setup lang="ts">
import { stageLabels, buttonLabels, choiceFields, type ScenarioCustomization, type ResponseMode, type RecipientStep, type FlowEvent, type OptionField } from '#shared/utils/recipient-flow'
const props = defineProps<{ mode: ResponseMode, images: { id: string, label: string }[], disabled?: boolean }>()
const model = defineModel<ScenarioCustomization>({ required: true })
const stages = computed<RecipientStep[]>(() => props.mode === 'greeting' ? ['opening','message','finished'] : ['opening','message','decision','preferences','accepted','declined'])
const buttons = computed<FlowEvent[]>(() => props.mode === 'greeting' ? ['open','continue'] : ['open','continue','accept','decline','finish'])
const optionFields = ['place','food','drinks','activity'] as const
function setPhoto(stage: RecipientStep, value: string) {
  if (value) model.value.photos[stage] = value
  else model.value.photos = Object.fromEntries(Object.entries(model.value.photos).filter(([key]) => key !== stage))
}
function add(field: OptionField) {
  const options = model.value.options[field] ?? []
  if (options.length < 6) model.value.options[field] = [...options, '']
}
function remove(field: OptionField, index: number) {
  const options = model.value.options[field]?.filter((_, i) => i !== index) ?? []
  if (options.length) model.value.options[field] = options
  else model.value.options = Object.fromEntries(Object.entries(model.value.options).filter(([key]) => key !== field))
}
</script>
<template>
  <details class="scenario-editor">
    <summary>Настроить экраны и ответы</summary>
    <fieldset class="editor-content" :disabled="disabled">
      <p class="demo-note">Пустой заголовок или кнопка оставляет стандартный текст. Получатель всегда может отказаться от встречи.</p>
      <div v-for="stage in stages" :key="stage" class="scenario-stage">
        <label class="field">{{ stageLabels[stage] }} — заголовок<input v-model="model.titles[stage]" class="ui-input" maxlength="120" placeholder="По умолчанию"></label>
        <label v-if="images.length" class="field">{{ stageLabels[stage] }} — фото<select class="ui-input" :value="model.photos[stage] ?? ''" @change="setPhoto(stage, ($event.target as HTMLSelectElement).value)"><option value="">Без отдельного фото</option><option v-for="image in images" :key="image.id" :value="image.id">{{ image.label }}</option></select></label>
      </div>
      <h3>Тексты кнопок</h3>
      <label v-for="button in buttons" :key="button" class="field">{{ buttonLabels[button] }} — текст кнопки<input v-model="model.buttons[button]" class="ui-input" maxlength="60" placeholder="По умолчанию"></label>
      <template v-if="mode === 'invitation'">
        <h3>Варианты ответов</h3><p class="demo-note">До шести вариантов на вопрос. Если варианты не заданы, для еды, напитков и занятий будут предложены готовые варианты. Получатель может выбрать свой.</p>
        <div v-for="field in optionFields" :key="field" class="scenario-stage">
          <strong>{{ choiceFields.find(item => item.id === field)?.label }}</strong>
          <div v-for="(_,index) in model.options[field] ?? []" :key="index" class="flex items-center gap-2"><input v-model="model.options[field]![index]" class="ui-input min-w-0 flex-1" maxlength="120" :aria-label="choiceFields.find(item => item.id === field)?.label + ' — вариант ' + (index + 1)"><button type="button" class="ui-button ui-button--secondary" :aria-label="'Удалить вариант ' + (index + 1)" @click="remove(field,index)">−</button></div>
          <button type="button" class="ui-button ui-button--secondary" :disabled="(model.options[field]?.length ?? 0) >= 6" @click="add(field)">Добавить вариант</button>
        </div>
      </template>
    </fieldset>
  </details>
</template>
<style scoped>
.scenario-editor{display:grid;padding:12px 0}.scenario-editor summary{cursor:pointer;font-weight:750;color:var(--brand-primary);padding:8px 0}.scenario-editor fieldset{margin-top:12px}.scenario-stage{display:grid;gap:10px;padding:10px 0}.scenario-stage strong{font-size:.95rem}
</style>
