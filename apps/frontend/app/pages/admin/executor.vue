<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { ExecutorField, ExecutorInput, ExecutorType, ExecutorView } from '#shared/types/executor'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Реквизиты исполнителя' })
type TextField = Exclude<ExecutorField, 'legal_type'>
type Field = { key: TextField, label: string, example: string, max: number, autocomplete?: string }
const sections: { title: string, fields: Field[] }[] = [
  { title: 'Основная информация', fields: [
    { key: 'legal_name', label: 'Полное наименование', example: 'Наименование организации или ФИО', max: 250, autocomplete: 'organization' },
    { key: 'legal_short_name', label: 'Сокращённое наименование', example: 'Краткое наименование исполнителя', max: 150 },
  ] },
  { title: 'Регистрационные реквизиты', fields: [
    { key: 'inn', label: 'ИНН', example: '10 или 12 цифр', max: 12 },
    { key: 'ogrn', label: 'ОГРН или ОГРНИП', example: '13 или 15 цифр', max: 15 },
    { key: 'kpp', label: 'КПП', example: '9 символов для юридического лица', max: 9 },
  ] },
  { title: 'Адреса', fields: [
    { key: 'legal_address', label: 'Адрес исполнителя', example: 'Индекс, город, улица, дом', max: 600, autocomplete: 'street-address' },
    { key: 'postal_address', label: 'Почтовый адрес', example: 'Если отличается от адреса исполнителя', max: 600 },
    { key: 'website', label: 'Адрес сайта', example: 'https://lovrenta.ru', max: 500, autocomplete: 'url' },
  ] },
  { title: 'Контактные данные', fields: [
    { key: 'email', label: 'Электронная почта', example: 'name@example.ru', max: 254, autocomplete: 'email' },
    { key: 'phone', label: 'Контактный телефон', example: '+7 (___) ___-__-__', max: 32, autocomplete: 'tel' },
    { key: 'support', label: 'Дополнительные контакты поддержки', example: 'Адрес или название канала поддержки', max: 250 },
    { key: 'support_telegram', label: 'Telegram поддержки', example: '@username', max: 33 },
  ] },
  { title: 'Налоговая информация', fields: [
    { key: 'tax_regime', label: 'Налоговый режим', example: 'Укажите применяемый налоговый режим', max: 120 },
  ] },
]
const state = ref<ExecutorView>()
const values = ref<Record<TextField, string>>({} as Record<TextField, string>)
const kind = ref<ExecutorType | ''>('')
const errors = ref<Partial<Record<ExecutorField, string>>>({})
const baseline = ref('')
const pending = ref(false)
const saving = ref(false)
const notice = ref('')
const failure = ref('')
const snapshot = () => JSON.stringify([kind.value, values.value])
const dirty = computed(() => !!state.value && snapshot() !== baseline.value)
const canLeave = useUnsavedChanges(() => dirty.value)
const required = computed(() => state.value ? (kind.value ? state.value.required_by_type[kind.value] : state.value.required_fields) : [])
const missing = computed(() => required.value.filter(field => field === 'legal_type' ? !kind.value : !values.value[field]?.trim()))

function apply(data: ExecutorView) {
  state.value = data
  kind.value = data.legal_type ?? ''
  for (const field of sections.flatMap(section => section.fields)) values.value[field.key] = data[field.key] ?? ''
  baseline.value = snapshot()
}
async function load() {
  if (pending.value || saving.value || !canLeave()) return
  pending.value = true; failure.value = ''; notice.value = ''
  try { apply(await $fetch<ExecutorView>('/api/admin/executor')); errors.value = {} }
  catch { failure.value = 'Не удалось загрузить реквизиты. Попробуйте обновить страницу.' }
  finally { pending.value = false }
}
async function save() {
  if (!state.value || saving.value || !dirty.value) return
  saving.value = true; errors.value = {}; failure.value = ''; notice.value = ''
  const body: ExecutorInput = { ...values.value, legal_type: kind.value || null, revision: state.value.revision }
  try {
    apply(await $fetch<ExecutorView>('/api/admin/executor', { method: 'PUT', body }))
    notice.value = 'Реквизиты сохранены.'
    await refreshNuxtData('public-branding')
  } catch (caught) {
    const result = caught as { statusCode?: number, data?: { detail?: { loc: string[], msg: string }[] | string } }
    if (Array.isArray(result.data?.detail)) {
      for (const issue of result.data.detail) errors.value[issue.loc.at(-1) as ExecutorField] = issue.msg
    }
    failure.value = result.statusCode === 409
      ? 'Настройки изменились в другой сессии. Ваш ввод сохранён на экране. Обновите данные перед повторным сохранением.'
      : 'Не удалось сохранить реквизиты. Проверьте отмеченные поля.'
  } finally { saving.value = false }
}
onMounted(load)
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Реквизиты исполнителя" description="Один источник данных для юридических документов и контактов сервиса." :refresh="load" :refreshing="pending" :refresh-disabled="saving" refresh-label="Обновить реквизиты" />
    <BaseNotice v-if="failure" kind="error">{{ failure }}</BaseNotice>
    <BaseNotice v-if="notice" kind="success">{{ notice }}</BaseNotice>
    <p v-if="pending" role="status">Загружаем реквизиты…</p>
    <form v-if="state" class="executor-form" @submit.prevent="save">
      <BaseNotice v-if="missing.length" kind="info">Обязательных полей осталось заполнить: {{ missing.length }}. Можно сохранить частично заполненные реквизиты, но публиковать документы можно только после их проверки.</BaseNotice>
      <BaseNotice v-else-if="!dirty && state.ready" kind="success">Обязательные реквизиты заполнены.</BaseNotice>
      <BaseNotice v-else kind="info">Проверьте значения и сохраните реквизиты.</BaseNotice>
      <section v-for="(section, index) in sections" :key="section.title" class="editor-panel editor-content">
        <h2>{{ section.title }}</h2>
        <div v-if="index === 0" class="field executor-type">
          <label class="field-label" for="executor-type">Организационно-правовая форма *</label>
          <select id="executor-type" v-model="kind" class="ui-input" :disabled="saving || pending" :aria-invalid="!!errors.legal_type || undefined" :aria-describedby="errors.legal_type ? 'executor-type-error' : undefined">
            <option value="">Выберите форму</option>
            <option v-for="(label, key) in state.legal_types" :key="key" :value="key">{{ label }}</option>
          </select>
          <span v-if="errors.legal_type" id="executor-type-error" class="field-error" role="alert">{{ errors.legal_type }}</span>
          <span class="field-hint">Если вы применяете НПД и зарегистрированы как ИП, выберите «Индивидуальный предприниматель».</span>
        </div>
        <div class="executor-fields">
          <BaseField v-for="field in section.fields" :key="field.key" v-model="values[field.key]" :label="field.label + (required.includes(field.key) ? ' *' : '')" :placeholder="field.example" :max-length="field.max" :autocomplete="field.autocomplete" :disabled="saving || pending" :error="errors[field.key]" @update:model-value="delete errors[field.key]" />
        </div>
      </section>
      <BaseButton type="submit" :loading="saving" :disabled="!dirty || pending">Сохранить реквизиты</BaseButton>
    </form>
  </main>
</template>

<style scoped>
.executor-form{display:grid;gap:12px}
.executor-form h2{font-weight:750}
.executor-fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:12px 16px}
.executor-type{max-width:480px}
.executor-form>button{justify-self:start}
</style>
