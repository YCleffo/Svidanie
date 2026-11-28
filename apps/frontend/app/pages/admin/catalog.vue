<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import { defaultPolicy, effects, effectLabels, type Effect } from '#shared/types/background'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import { allAnimations, allThemes, animationLabels, themeLabels, type AdminCatalog, type AdminTemplate, type Category, type TemplateContent, type TemplateVersion, type Theme } from '#shared/types/catalog'
import { createPreviewDraft } from '#shared/utils/invitation-preview'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Шаблоны и категории' })
const catalog = ref<AdminCatalog>({ categories: [], templates: [] })
const category = ref<Category | null>(null)
const template = ref<AdminTemplate | null>(null)
const history = ref<TemplateVersion[]>([])
const busy = ref(false)
const error = ref('')
const success = ref('')
const categoryNew = ref(false)
const templateNew = ref(false)
const savedContent = ref('')
const dirty = computed(() => JSON.stringify(template.value?.content) !== savedContent.value)
const selectedCategory = computed(() => catalog.value.categories.find(item => item.id === template.value?.category_id))
const preview = computed(() => template.value ? createPreviewDraft({ id: template.value.id, category_id: template.value.category_id, version: template.value.published_version ?? 0, content: template.value.content }, selectedCategory.value) : null)

async function load() {
  catalog.value = await $fetch<AdminCatalog>('/api/admin/catalog')
}
onMounted(async () => { try { await load() } catch { error.value = 'Не удалось загрузить каталог.' } })
function editCategory(item: Category) {
  categoryNew.value = false
  category.value = { ...item }
}
function newCategory() {
  categoryNew.value = true
  category.value = { id: '', label: '', description: '', icon: 'heart', enabled: true, sort_order: 100, revision: 0 }
}
function freshContent(): TemplateContent {
  return { label: '', title: '', message: '', themes: ['rose'], default_theme: 'rose', mode: 'greeting', animation: 'none', background: defaultPolicy() }
}
function newTemplate() {
  templateNew.value = true
  template.value = { id: '', category_id: catalog.value.categories[0]?.id ?? '', content: freshContent(), revision: 0, published_version: null, latest_version: 0 }
  history.value = []
}
async function editTemplate(item: AdminTemplate) {
  templateNew.value = false
  template.value = { ...item, content: { ...item.content, themes: [...item.content.themes], background: JSON.parse(JSON.stringify(item.content.background ?? defaultPolicy())) as ReturnType<typeof defaultPolicy> } }
  savedContent.value = JSON.stringify(item.content)
  history.value = []
  try { history.value = await $fetch<TemplateVersion[]>('/api/admin/catalog/templates/' + item.id + '/versions') }
  catch { error.value = 'Не удалось загрузить версии.' }
}
async function action(fn: () => Promise<void>, message: string) {
  if (busy.value) return
  busy.value = true; error.value = ''; success.value = ''
  try { await fn(); await load(); success.value = message }
  catch { error.value = 'Не удалось выполнить действие. Проверьте поля и актуальность версии.' }
  finally { busy.value = false }
}
async function saveCategory() {
  if (!category.value) return
  const { id, revision, ...content } = category.value
  await action(async () => {
    const row = categoryNew.value
      ? await $fetch<Category>('/api/admin/catalog/categories', { method: 'POST', body: { id, ...content } })
      : await $fetch<Category>('/api/admin/catalog/categories/' + id, { method: 'PUT', body: { revision, ...content } })
    editCategory(row)
  }, 'Категория сохранена.')
}
async function saveTemplate() {
  if (!template.value) return
  const { id, category_id, revision, content } = template.value
  await action(async () => {
    const row = templateNew.value
      ? await $fetch<AdminTemplate>('/api/admin/catalog/templates', { method: 'POST', body: { id, category_id, content } })
      : await $fetch<AdminTemplate>('/api/admin/catalog/templates/' + id, { method: 'PUT', body: { revision, content } })
    await editTemplate(row)
  }, 'Черновик сохранён.')
}
async function publication(operation: 'publish' | 'unpublish') {
  const row = template.value
  if (!row || templateNew.value) return
  await action(async () => {
    const result = await $fetch<AdminTemplate>('/api/admin/catalog/templates/' + row.id + '/' + operation, { method: 'POST', body: { revision: row.revision } })
    await editTemplate(result)
  }, operation === 'publish' ? 'Версия опубликована.' : 'Шаблон снят с публикации.')
}
function toggleEffect(effect: Effect) {
  const policy = template.value?.content.background
  if (!policy || effect === 'none') return
  policy.effects = policy.effects.includes(effect) ? policy.effects.filter(item => item !== effect) : [...policy.effects, effect]
  if (!policy.effects.includes(policy.default.effect)) policy.default.effect = 'none'
}
function moveEffect(index: number, delta: number) {
  const policy = template.value?.content.background
  if (!policy || index + delta < 0 || index + delta >= policy.effects.length) return
  const other = policy.effects[index + delta]!
  policy.effects[index + delta] = policy.effects[index]!
  policy.effects[index] = other
}
function clampPolicy() {
  const policy = template.value?.content.background
  if (!policy) return
  policy.default.density = Math.min(policy.default.density, policy.max_density)
  policy.default.speed = Math.min(policy.default.speed, policy.max_speed)
  policy.default.opacity = Math.min(policy.default.opacity, policy.max_opacity)
}
function toggleTheme(theme: Theme) {
  const content = template.value?.content
  if (!content) return
  if (content.themes.includes(theme)) {
    if (content.themes.length === 1) return
    content.themes = content.themes.filter(item => item !== theme)
    if (content.default_theme === theme) content.default_theme = content.themes[0]!
  } else content.themes.push(theme)
}
</script>

<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Шаблоны и категории</h1><p>Черновики не видны посетителям до публикации.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <section class="editor-panel editor-content">
      <h2>Категории</h2>
      <BaseButton :disabled="busy" @click="newCategory">Добавить категорию</BaseButton>
      <div v-for="item in catalog.categories" :key="item.id" class="admin-record"><div><strong>{{ item.label }}</strong><small>{{ item.enabled ? 'Включена' : 'Скрыта' }} · {{ item.id }}</small></div><BaseButton variant="secondary" :disabled="busy" @click="editCategory(item)">Редактировать</BaseButton></div>
      <form v-if="category" class="editor-content" @submit.prevent="saveCategory">
        <label class="field">Код категории<input v-model="category.id" class="ui-input" :disabled="!categoryNew || busy" required pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="64"></label>
        <label class="field">Название категории<input v-model="category.label" class="ui-input" required maxlength="80"></label>
        <label class="field">Описание категории<input v-model="category.description" class="ui-input" required maxlength="200"></label>
        <label class="field">Значок<select v-model="category.icon" class="ui-input"><option value="heart">Сердце</option><option value="gift">Подарок</option><option value="flower">Цветок</option></select></label>
        <label class="field">Порядок<input v-model.number="category.sort_order" type="number" min="0" max="10000" class="ui-input" required></label>
        <label class="scenario-option"><input v-model="category.enabled" type="checkbox"> Показывать категорию</label>
        <BaseButton type="submit" :disabled="busy">Сохранить категорию</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="category = null">Закрыть</BaseButton>
      </form>
    </section>
    <section class="editor-panel editor-content">
      <h2>Шаблоны</h2>
      <BaseButton :disabled="busy || !catalog.categories.length" @click="newTemplate">Добавить шаблон</BaseButton>
      <div v-for="item in catalog.templates" :key="item.id" class="admin-record"><div><strong>{{ item.content.label }}</strong><small>{{ item.id }} · {{ item.published_version ? 'Версия ' + item.published_version : 'Не опубликован' }}</small></div><BaseButton variant="secondary" :disabled="busy" @click="editTemplate(item)">Открыть шаблон</BaseButton></div>
      <form v-if="template" class="editor-content" @submit.prevent="saveTemplate">
        <label class="field">Код шаблона<input v-model="template.id" class="ui-input" :disabled="!templateNew || busy" required pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="64"></label>
        <label class="field">Категория<select v-model="template.category_id" class="ui-input" :disabled="!templateNew || busy" required><option v-for="item in catalog.categories" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
        <label class="field">Название шаблона<input v-model="template.content.label" class="ui-input" required maxlength="80"></label>
        <label class="field">Заголовок открытки<input v-model="template.content.title" class="ui-input" required maxlength="120"></label>
        <label class="field">Текст по умолчанию<textarea v-model="template.content.message" class="ui-input" required maxlength="240" rows="3" /></label>
        <fieldset class="scenario-options"><legend>Доступные темы</legend><label v-for="theme in allThemes" :key="theme" class="scenario-option"><input type="checkbox" :checked="template.content.themes.includes(theme)" @change="toggleTheme(theme)">{{ themeLabels[theme] }}</label></fieldset>
        <label class="field">Тема по умолчанию<select v-model="template.content.default_theme" class="ui-input"><option v-for="theme in template.content.themes" :key="theme" :value="theme">{{ themeLabels[theme] }}</option></select></label>
        <label class="field">Анимация<select v-model="template.content.animation" class="ui-input"><option v-for="animation in allAnimations" :key="animation" :value="animation">{{ animationLabels[animation] }}</option></select></label>
        <fieldset v-if="template.content.background" class="editor-content">
          <legend>Фоновые эффекты шаблона</legend>
          <label v-for="effect in effects" :key="effect" class="scenario-option"><input type="checkbox" :checked="template.content.background.effects.includes(effect)" :disabled="effect === 'none'" @change="toggleEffect(effect)">{{ effectLabels[effect] }}</label>
          <div v-for="(effect, index) in template.content.background.effects" :key="effect" class="row"><span>{{ effectLabels[effect] }}</span><button type="button" :disabled="index === 0" @click="moveEffect(index, -1)">↑</button><button type="button" :disabled="index === template.content.background.effects.length - 1" @click="moveEffect(index, 1)">↓</button></div>
          <label class="field">Максимальная плотность<input v-model.number="template.content.background.max_density" type="number" min="1" max="3" required class="ui-input" @change="clampPolicy"></label>
          <label class="field">Максимальная скорость<input v-model.number="template.content.background.max_speed" type="number" min="1" max="3" required class="ui-input" @change="clampPolicy"></label>
          <label class="field">Максимальная непрозрачность (%)<input v-model.number="template.content.background.max_opacity" type="number" min="20" max="80" required class="ui-input" @change="clampPolicy"></label>
          <BackgroundEditor v-model="template.content.background.default" :policy="template.content.background" />
        </fieldset>
        <label class="field">Сценарий<select v-model="template.content.mode" class="ui-input"><option value="greeting">Поздравление</option><option value="invitation">Приглашение</option></select></label>
        <p v-if="template.content.mode === 'invitation'">После согласия все детали встречи выбирает получатель. Порядок вопросов един для всех приглашений.</p>
        <InvitationCard v-if="preview" :draft="preview" />
        <BaseButton type="submit" :disabled="busy">Сохранить черновик</BaseButton>
        <p class="demo-note">Публикуется последняя сохранённая версия, не несохранённые изменения формы.</p>
        <BaseButton v-if="!templateNew" :disabled="busy || dirty" @click="publication('publish')">Опубликовать сохранённый черновик</BaseButton>
        <BaseButton v-if="template.published_version" variant="secondary" :disabled="busy" @click="publication('unpublish')">Снять с публикации</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="template = null">Закрыть шаблон</BaseButton>
        <template v-if="history.length"><h3>История версий</h3><div v-for="version in history" :key="version.version" class="admin-record"><div><strong>Версия {{ version.version }}</strong><small>{{ version.content.title }}</small></div><span>{{ template.published_version === version.version ? 'Опубликована' : 'Архив' }}</span></div></template>
      </form>
    </section>
  </main>
</template>
