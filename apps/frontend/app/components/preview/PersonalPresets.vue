<script setup lang="ts">
import { Bookmark, Plus, Trash2, Pencil, Check } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import { effectLabels, type Background, type BackgroundPolicy } from '#shared/types/background'
import { themeAllowed, themeLabels, type BaseTheme, type Theme } from '#shared/types/catalog'
import type { OpeningEffect } from '#shared/utils/recipient-flow'
import type { PresetSettings, VisualPreset } from '#shared/types/visual-presets'

const props = defineProps<{ templateId?: string, theme?: Theme, background?: Background, openingEffect?: OpeningEffect, policy?: BackgroundPolicy, themes?: BaseTheme[], disabled?: boolean }>()
const emit = defineEmits<{ apply: [value: VisualPreset] }>()
const open = ref(false)
const rows = ref<VisualPreset[]>([])
const name = ref('')
const editing = ref<string | null>(null)
const requestId = ref('')
const removing = ref<VisualPreset | null>(null)
const busy = ref(false)
const loaded = ref(false)
const error = ref('')
const notice = ref('')
const request = { retry: 0, timeout: 10000 } as const
const inConstructor = computed(() => props.templateId !== undefined)
const compatible = (value: VisualPreset) => !!props.policy && value.template_id === props.templateId && themeAllowed(props.themes ?? [], value.theme) && props.policy.effects.includes(value.background.effect) && value.background.density <= props.policy.max_density && value.background.speed <= props.policy.max_speed && value.background.opacity <= props.policy.max_opacity
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''; loaded.value = false
  try { rows.value = await $fetch<VisualPreset[]>('/api/identity/presets', request); loaded.value = true }
  catch { error.value = 'Не удалось загрузить шаблоны.' }
  finally { busy.value = false }
}
function show() {
  name.value = ''; editing.value = null; requestId.value = ''; removing.value = null; notice.value = ''
  open.value = true; void load()
}
onMounted(() => { if (!inConstructor.value) void load() })
function edit(row: VisualPreset) {
  if (busy.value) return
  editing.value = row.id; name.value = row.name; requestId.value = row.id; removing.value = null
}
function resetEditor() { name.value = ''; editing.value = null; requestId.value = '' }
async function save() {
  if (busy.value || !loaded.value || !name.value.trim()) return
  const old = rows.value.find(row => row.id === editing.value)
  if (editing.value && !old) return
  const { templateId, theme, background, openingEffect } = props
  if (!old && (!templateId || !theme || !background || !openingEffect)) return
  requestId.value ||= crypto.randomUUID()
  const payload: PresetSettings = old ? {
    name: name.value.trim(), template_id: old.template_id, theme: old.theme,
    background: old.background, opening_effect: old.opening_effect,
  } : {
    name: name.value.trim(), template_id: templateId!, theme: theme!,
    background: { ...background! }, opening_effect: openingEffect!,
  }
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const row = await $fetch<VisualPreset>('/api/identity/presets/' + requestId.value, { ...request, method: 'PUT', body: payload })
    rows.value = [row, ...rows.value.filter(item => item.id !== row.id)]
    resetEditor(); notice.value = 'Шаблон сохранён.'
  } catch { error.value = 'Не удалось сохранить шаблон. Проверьте доступность оформления и лимит 15 шаблонов.' }
  finally { busy.value = false }
}
async function remove() {
  if (!removing.value || busy.value) return
  const id = removing.value.id
  busy.value = true; error.value = ''; notice.value = ''
  try {
    await $fetch('/api/identity/presets/' + id, { ...request, method: 'DELETE' })
    rows.value = rows.value.filter(row => row.id !== id)
    if (editing.value === id) resetEditor()
    removing.value = null
  } catch { error.value = 'Не удалось удалить шаблон.' }
  finally { busy.value = false }
}
function apply(row: VisualPreset) {
  if (!compatible(row) || busy.value) return
  emit('apply', row); open.value = false
}
</script>
<template>
  <BaseButton v-if="inConstructor" variant="secondary" :disabled="disabled || !templateId" block @click="show"><Bookmark :size="17" aria-hidden="true" />Мои шаблоны</BaseButton>
  <component :is="inConstructor ? BaseDialog : 'div'" v-bind="inConstructor ? { modelValue: open, title: 'Мои шаблоны', closeDisabled: busy } : {}" @update:model-value="open = $event">
    <div class="editor-content">
      <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
      <BaseNotice v-if="notice" kind="info">{{ notice }}</BaseNotice>
      <p v-if="busy && !loaded" role="status">Загрузка…</p>
      <template v-if="loaded">
        <p v-if="!rows.length">Пока нет сохранённых шаблонов.</p>
        <div v-for="row in rows" :key="row.id" class="personal-preset-row">
          <div class="personal-preset-info"><strong>{{ row.name }}</strong><small>{{ themeLabels[row.theme] }} · {{ effectLabels[row.background.effect] }}</small><small v-if="inConstructor && !compatible(row)">Для другого базового шаблона или недоступного оформления</small><NuxtLink v-if="!inConstructor" :to="{ path: '/constructor', query: { template: row.template_id, preset: row.id } }" class="back-link">Открыть в конструкторе</NuxtLink></div>
          <BaseButton v-if="inConstructor" icon-only variant="secondary" :disabled="busy || !compatible(row)" :aria-label="'Применить ' + row.name" title="Применить" @click="apply(row)"><Check :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton icon-only variant="secondary" :disabled="busy || !!removing" :aria-label="'Переименовать ' + row.name" title="Переименовать" @click="edit(row)"><Pencil :size="17" aria-hidden="true" /></BaseButton>
          <BaseButton icon-only variant="secondary" :disabled="busy || !!removing" :aria-label="'Удалить ' + row.name" title="Удалить" @click="removing = row"><Trash2 :size="17" aria-hidden="true" /></BaseButton>
        </div>
        <template v-if="removing">
          <p>Удалить шаблон «{{ removing.name }}»? Уже созданные открытки не изменятся.</p>
          <BaseButton :loading="busy" @click="remove">Удалить шаблон</BaseButton>
          <BaseButton variant="secondary" :disabled="busy" @click="removing = null">Отмена</BaseButton>
        </template>
        <form v-else-if="editing || (inConstructor && rows.length < 15)" class="editor-content" @submit.prevent="save">
          <BaseField v-model="name" label="Название шаблона" :max-length="60" :disabled="busy" />
          <BaseButton type="submit" :loading="busy" :disabled="!name.trim()" block><Plus v-if="!editing" :size="17" aria-hidden="true" />{{ editing ? 'Сохранить название' : 'Сохранить текущее оформление' }}</BaseButton>
          <BaseButton v-if="editing" variant="secondary" :disabled="busy" @click="resetEditor">Отмена</BaseButton>
        </form>
        <p v-else-if="inConstructor">Достигнут лимит 15 шаблонов.</p>
        <NuxtLink v-else to="/constructor" class="ui-button ui-button--secondary ui-button--block">Создать оформление</NuxtLink>
      </template>
      <BaseButton v-else variant="secondary" :loading="busy" @click="load">Обновить список</BaseButton>
    </div>
  </component>
</template>
<style scoped>
.personal-preset-row{display:flex;align-items:center;gap:6px;padding-block:10px;border-bottom:1px solid var(--line);min-width:0}
.personal-preset-row:last-of-type{border-bottom:0}
.personal-preset-info{display:grid;flex:1;min-width:0;overflow-wrap:anywhere;gap:3px}
.personal-preset-info small{color:var(--muted)}
</style>
