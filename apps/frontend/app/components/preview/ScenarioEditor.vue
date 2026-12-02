<script setup lang="ts">
import { stageLabels, buttonLabels, type ScenarioCustomization, type ResponseMode, type RecipientStep, type FlowEvent } from '#shared/utils/recipient-flow'
const props = defineProps<{ mode: ResponseMode, images: { id: string, label: string }[], disabled?: boolean }>()
const model = defineModel<ScenarioCustomization>({ required: true })
const stages = computed<RecipientStep[]>(() => props.mode === 'invitation' ? ['opening','message','decision','preferences','accepted','declined'] : model.value.gift ? ['opening','message','gift','wish','finished'] : ['opening','message','finished'])
const buttons = computed<FlowEvent[]>(() => props.mode === 'invitation' ? ['open','continue','accept','decline','finish'] : model.value.gift ? ['open','continue','reveal','finish'] : ['open','continue'])
function setPhoto(stage: RecipientStep, value: string) {
  if (value) model.value.photos[stage] = value
  else model.value.photos = Object.fromEntries(Object.entries(model.value.photos).filter(([key]) => key !== stage))
}
</script>
<template>
  <details class="scenario-editor">
    <summary>Тексты и фото на экранах</summary>
    <fieldset class="editor-content" :disabled="disabled">
      <p class="demo-note">Пустое поле оставляет стандартный текст.</p>
      <div v-for="stage in stages" :key="stage" class="scenario-stage">
        <label class="field">{{ stageLabels[stage] }} — заголовок<input v-model="model.titles[stage]" class="ui-input" maxlength="120" placeholder="По умолчанию"></label>
        <label v-if="images.length" class="field">{{ stageLabels[stage] }} — фото<select class="ui-input" :value="model.photos[stage] ?? ''" @change="setPhoto(stage, ($event.target as HTMLSelectElement).value)"><option value="">Без отдельного фото</option><option v-for="image in images" :key="image.id" :value="image.id">{{ image.label }}</option></select></label>
      </div>
      <h3>Тексты кнопок</h3>
      <label v-for="button in buttons" :key="button" class="field">{{ buttonLabels[button] }} — текст кнопки<input v-model="model.buttons[button]" class="ui-input" maxlength="60" placeholder="По умолчанию"></label>
    </fieldset>
  </details>
</template>
<style scoped>
.scenario-editor{display:grid;padding:12px 0}.scenario-editor summary{cursor:pointer;font-weight:750;color:var(--brand-primary);padding:8px 0}.scenario-editor fieldset{margin-top:12px}.scenario-stage{display:grid;gap:10px;padding:10px 0}.scenario-stage strong{font-size:.95rem}
</style>
