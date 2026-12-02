<script setup lang="ts">
import { ChevronDown } from '@lucide/vue'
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
    <summary><span>Тексты и фото на экранах</span><ChevronDown :size="19" aria-hidden="true" /></summary>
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
.scenario-editor{display:grid;padding:6px 0}
.scenario-editor summary{display:flex;align-items:center;justify-content:space-between;gap:8px;list-style:none;cursor:pointer;font-weight:750;color:var(--brand-primary);padding:10px 0}
.scenario-editor summary::-webkit-details-marker{display:none}
.scenario-editor summary svg{transition:transform .18s ease}
.scenario-editor[open] summary svg{transform:rotate(180deg)}
.scenario-editor fieldset{display:grid;gap:8px;margin-top:4px;min-width:0}
.scenario-stage{display:grid;gap:6px;padding:3px 0}
@media(prefers-reduced-motion:reduce){.scenario-editor summary svg{transition:none}}
</style>
