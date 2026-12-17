<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { Plus, Pencil, ChevronRight, ArrowUp, ArrowDown, Heart, Gift, Flower2 } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseColorPicker from '~/components/ui/BaseColorPicker.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AdminPage } from '#shared/types/admin'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BackgroundEditor from '~/components/preview/BackgroundEditor.vue'
import { defaultPolicy, effects, effectLabels, type Effect } from '#shared/types/background'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import { allAnimations, animationLabels, baseThemes, cardColorVars, themeCardColors, themeLabels, vividTheme, type AdminCatalog, type AdminTemplate, type BaseTheme, type Category, type TemplateColors, type TemplateContent, type TemplateVersion } from '#shared/types/catalog'
import { contrastRatio } from '#shared/utils/brand-color'
import { createPreviewDraft } from '#shared/utils/invitation-preview'
import { formFingerprint } from '#shared/utils/form-state'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Шаблоны и категории' })
const catalog = ref<AdminCatalog>({ categories: [], templates: [] })
const category = ref<Category | null>(null)
const template = ref<AdminTemplate | null>(null)
const history = ref<AdminPage<TemplateVersion>>({ items: [], total: 0 })
const historyPaging = reactive({ offset: 0, limit: 15 })
const historyError = ref(false)
const busy = ref(false)
const loading = ref(false)
const historyLoading = ref(false)
let historyRequest = 0
const error = ref('')
const listError = ref('')
const success = ref('')
const editorError = ref('')
const editorSuccess = ref('')
const categoryNew = ref(false)
const templateNew = ref(false)
const categoryOpen = ref(false)
const templateOpen = ref(false)
const discard = ref(false)
const mobilePreview = ref(false)
const templateForm = useTemplateRef<HTMLFormElement>('templateForm')
async function submitTemplateForm() {
  mobilePreview.value = false
  await nextTick()
  templateForm.value?.requestSubmit()
}
const savedContent = ref('')
const savedCategory = ref('')
const categoryPaging = reactive({ offset: 0, limit: 15 })
const templatePaging = reactive({ offset: 0, limit: 15 })
const categories = computed(() => catalog.value.categories.slice(categoryPaging.offset, categoryPaging.offset + categoryPaging.limit))
const templates = computed(() => catalog.value.templates.slice(templatePaging.offset, templatePaging.offset + templatePaging.limit))
function templateSnapshot() {
  const row = template.value
  return formFingerprint(row ? { id: row.id, category_id: row.category_id, content: row.content } : null)
}
const dirty = computed(() => templateSnapshot() !== savedContent.value)
const categoryDirty = computed(() => formFingerprint(category.value) !== savedCategory.value)
useUnsavedChanges(() => (categoryOpen.value && categoryDirty.value) || (templateOpen.value && dirty.value))
const selectedCategory = computed(() => catalog.value.categories.find(item => item.id === template.value?.category_id))
const preview = computed(() => template.value ? createPreviewDraft({ id: template.value.id, category_id: template.value.category_id, version: template.value.published_version ?? 0, content: template.value.content }, selectedCategory.value) : null)

function closeEditor(kind: 'category' | 'template') {
  if (kind === 'category') categoryOpen.value = false
  else { templateOpen.value = false; historyRequest++; historyLoading.value = false }
  discard.value = false
  editorError.value = ''; editorSuccess.value = ''
}
function requestClose(kind: 'category' | 'template') {
  if (!(kind === 'category' ? categoryOpen.value : templateOpen.value)) return
  if (busy.value) return
  if (kind === 'category' ? categoryDirty.value : dirty.value) {
    discard.value = true
    return
  }
  closeEditor(kind)
}
const categoryDialog = computed({ get: () => categoryOpen.value, set: (value: boolean) => { if (!value) requestClose('category') } })
const templateDialog = computed({ get: () => templateOpen.value, set: (value: boolean) => { if (!value) requestClose('template') } })
function beginEditor() {
  discard.value = false; mobilePreview.value = false
  editorError.value = ''; editorSuccess.value = ''; success.value = ''
}
async function load() {
  catalog.value = await $fetch<AdminCatalog>('/api/admin/catalog')
  listError.value = ''
}
async function reload() {
  if (loading.value || busy.value) return
  loading.value = true; listError.value = ''
  try { await load() }
  catch { listError.value = 'Не удалось загрузить каталог.' }
  finally { loading.value = false }
}
onMounted(reload)
function editCategory(item: Category) {
  categoryNew.value = false
  category.value = { ...item }
  savedCategory.value = formFingerprint(category.value)
  beginEditor()
  categoryOpen.value = true
}
function newCategory() {
  categoryNew.value = true
  category.value = { id: '', label: '', description: '', icon: 'heart', enabled: true, sort_order: 100, revision: 0 }
  savedCategory.value = formFingerprint(category.value)
  beginEditor()
  categoryOpen.value = true
}
function freshContent(): TemplateContent {
  return { label: '', title: '', message: '', themes: ['rose'], default_theme: 'rose', mode: 'greeting', animation: 'none', background: defaultPolicy() }
}
function newTemplate() {
  templateNew.value = true
  template.value = { id: '', category_id: catalog.value.categories[0]?.id ?? '', content: freshContent(), revision: 0, published_version: null, latest_version: 0 }
  savedContent.value = templateSnapshot()
  history.value = { items: [], total: 0 }
  historyError.value = false
  beginEditor()
  templateOpen.value = true
}
async function editTemplate(item: AdminTemplate) {
  const opening = !templateOpen.value
  templateNew.value = false
  template.value = { ...item, content: { ...item.content, themes: [...item.content.themes], background: JSON.parse(JSON.stringify(item.content.background ?? defaultPolicy())) as ReturnType<typeof defaultPolicy> } }
  savedContent.value = templateSnapshot()
  if (opening) beginEditor()
  templateOpen.value = true
  history.value = { items: [], total: 0 }
  historyPaging.offset = 0
  await loadHistory()
}
async function loadHistory() {
  const id = template.value?.id
  if (!id) return
  const request = ++historyRequest
  historyLoading.value = true
  historyError.value = false
  try {
    const versions = await $fetch<AdminPage<TemplateVersion>>('/api/admin/catalog/templates/' + id + '/versions', {
      query: { ...historyPaging, include_total: true },
    })
    if (request === historyRequest) history.value = versions
  } catch {
    if (request === historyRequest) historyError.value = true
  } finally {
    if (request === historyRequest) historyLoading.value = false
  }
}
async function action(fn: () => Promise<void>, message: string) {
  if (busy.value) return false
  busy.value = true; editorError.value = ''; editorSuccess.value = ''; success.value = ''; discard.value = false
  try {
    await fn()
    if (categoryOpen.value || templateOpen.value) editorSuccess.value = message
    else success.value = message
    try { await load() } catch {
      if (categoryOpen.value || templateOpen.value) editorError.value = 'Изменения сохранены, но список не обновился. Откройте раздел повторно.'
      else error.value = 'Изменения сохранены, но список не обновился. Откройте раздел повторно.'
    }
  }
  catch { editorError.value = 'Не удалось выполнить действие. Проверьте поля и актуальность версии.'; return false }
  finally { busy.value = false }
  return true
}
async function saveCategory() {
  if (!category.value) return
  const { id, revision, ...content } = category.value
  const saved = await action(async () => {
    const row = categoryNew.value
      ? await $fetch<Category>('/api/admin/catalog/categories', { method: 'POST', body: { id, ...content } })
      : await $fetch<Category>('/api/admin/catalog/categories/' + id, { method: 'PUT', body: { revision, ...content } })
    category.value = row
    savedCategory.value = formFingerprint(row)
  }, 'Категория сохранена.')
  if (saved) {
    error.value = editorError.value
    closeEditor('category')
    success.value = 'Категория сохранена.'
  }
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
  if (!row || templateNew.value || dirty.value) return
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
function toggleTheme(theme: BaseTheme) {
  const content = template.value?.content
  if (!content) return
  if (content.themes.includes(theme)) {
    if (content.themes.length === 1) return
    content.themes = content.themes.filter(item => item !== theme)
    if (content.default_theme === theme) content.default_theme = content.themes[0]!
  } else content.themes.push(theme)
}
const categoryIcons = { heart: Heart, gift: Gift, flower: Flower2 }
function paletteFromTheme(theme: BaseTheme): TemplateColors {
  const pair = themeCardColors[theme]
  return { accent: pair.ink, surface: pair.surface, ink: pair.ink }
}
const paletteEnabled = computed({
  get: () => !!template.value?.content.colors,
  set: (value: boolean) => {
    const content = template.value?.content
    if (content) content.colors = value ? paletteFromTheme(content.default_theme) : null
  },
})
const paletteInvalid = computed(() => {
  const colors = template.value?.content.colors
  return !!colors && (contrastRatio(colors.ink, colors.surface) < 4.5 || contrastRatio(colors.accent, colors.surface) < 3)
})
function resetPalette() {
  const content = template.value?.content
  if (content?.colors) content.colors = paletteFromTheme(content.default_theme)
}
function templateStatus(item: AdminTemplate) {
  if (!item.published_version) return { tone: 'muted', label: 'Не опубликован' }
  if (item.latest_version > item.published_version) return { tone: 'info', label: 'Есть черновик' }
  return { tone: 'ok', label: 'Опубликована' }
}
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Шаблоны и категории" :refresh="reload" :refreshing="loading" :refresh-disabled="busy" refresh-label="Обновить" />
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
    <BaseButton v-if="listError" variant="secondary" :disabled="loading || busy" @click="reload">Повторить загрузку</BaseButton>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <p v-if="loading" role="status">Загрузка каталога…</p>
    <div class="catalog-lists">
      <section class="editor-panel catalog-panel">
        <div class="catalog-list-heading"><div class="catalog-list-title"><h2>Категории</h2><small aria-label="Всего категорий">{{ catalog.categories.length }}</small></div><BaseButton :disabled="busy || loading" @click="newCategory"><Plus :size="17" aria-hidden="true" />Добавить категорию</BaseButton></div>
        <p v-if="!loading && !catalog.categories.length" class="demo-note">Категорий пока нет.</p>
        <div class="catalog-rows">
          <div v-for="item in categories" :key="item.id" class="admin-record catalog-record"><span class="category-chip" aria-hidden="true"><component :is="categoryIcons[item.icon]" :size="18" /></span><div><strong>{{ item.label }}</strong><small>{{ item.description }}</small></div><span class="status-chip" :data-tone="item.enabled ? 'ok' : 'muted'">{{ item.enabled ? 'Включена' : 'Скрыта' }}</span><BaseButton icon-only variant="ghost" :disabled="busy" :aria-label="'Редактировать категорию ' + item.label" title="Редактировать" @click="editCategory(item)"><Pencil :size="18" aria-hidden="true" /></BaseButton></div>
        </div>
        <BasePagination v-bind="categoryPaging" :total="catalog.categories.length" label="Страницы категорий" @change="Object.assign(categoryPaging, $event)" />
      </section>
      <section class="editor-panel catalog-panel">
        <div class="catalog-list-heading"><div class="catalog-list-title"><h2>Шаблоны</h2><small aria-label="Всего шаблонов">{{ catalog.templates.length }}</small></div><BaseButton :disabled="busy || loading || !catalog.categories.length" @click="newTemplate"><Plus :size="17" aria-hidden="true" />Добавить шаблон</BaseButton></div>
        <p v-if="!loading && !catalog.templates.length" class="demo-note">Шаблонов пока нет.</p>
        <div class="catalog-tiles">
          <button v-for="item in templates" :key="item.id" type="button" class="catalog-tile" :disabled="busy" :aria-label="'Открыть шаблон ' + item.content.label" title="Открыть шаблон" @click="editTemplate(item)">
            <span class="template-style-art" :data-theme="vividTheme(item.content.default_theme)" :style="cardColorVars(item.content.colors)" aria-hidden="true"><span class="template-style-paper" /><span class="template-style-envelope" /></span>
            <span class="catalog-tile-body"><strong>{{ item.content.label }}</strong><small>{{ item.content.title }}</small></span>
            <span class="catalog-tile-foot"><span class="status-chip" :data-tone="templateStatus(item).tone">{{ templateStatus(item).label }}</span><small>{{ item.id }}</small></span>
          </button>
        </div>
        <BasePagination v-bind="templatePaging" :total="catalog.templates.length" label="Страницы шаблонов" @change="Object.assign(templatePaging, $event)" />
      </section>
    </div>
    <BaseDialog v-model="categoryDialog" :title="categoryNew ? 'Добавить категорию' : 'Редактировать категорию'" :close-disabled="busy">
      <form v-if="categoryOpen && category" id="catalog-category-form" class="editor-content" @submit.prevent="saveCategory">
        <fieldset class="catalog-fields" :disabled="busy">
          <label class="field">Код категории<input v-model="category.id" class="ui-input" :disabled="!categoryNew || busy" required pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="64" placeholder="Например, birthday"></label>
          <label class="field">Название категории<input v-model="category.label" class="ui-input" required maxlength="80" placeholder="Например, День рождения"></label>
          <label class="field">Описание категории<input v-model="category.description" class="ui-input" required maxlength="200" placeholder="Краткое описание категории"></label>
          <label class="field">Значок<select v-model="category.icon" class="ui-input"><option value="heart">Сердце</option><option value="gift">Подарок</option><option value="flower">Цветок</option></select></label>
          <label class="field">Порядок<input v-model.number="category.sort_order" type="number" min="0" max="10000" class="ui-input" required placeholder="100"></label>
          <BaseSwitch v-model="category.enabled" label="Показывать категорию" :disabled="busy" />
        </fieldset>
      </form>
      <template #footer>
        <BaseNotice v-if="editorError && categoryOpen" kind="error">{{ editorError }}</BaseNotice>
        <template v-if="discard && categoryOpen">
          <p role="alert">Закрыть без сохранения изменений?</p>
          <div class="catalog-actions ui-action-group"><BaseButton variant="secondary" @click="discard = false">Продолжить редактирование</BaseButton><BaseButton @click="closeEditor('category')">Не сохранять</BaseButton></div>
        </template>
        <div v-else class="catalog-actions ui-action-group"><BaseButton variant="secondary" :disabled="busy" @click="requestClose('category')">Закрыть</BaseButton><BaseButton type="submit" form="catalog-category-form" :loading="busy">Сохранить категорию</BaseButton></div>
      </template>
    </BaseDialog>
    <BaseDialog v-model="templateDialog" :title="templateNew ? 'Добавить шаблон' : 'Редактировать шаблон'" size="wide" :close-disabled="busy">
      <div v-if="templateOpen && template" class="catalog-template-layout" :data-preview="mobilePreview">
        <div class="catalog-mobile-tabs" role="group" aria-label="Режим редактора"><BaseButton :variant="mobilePreview ? 'secondary' : 'primary'" :aria-pressed="!mobilePreview" @click="mobilePreview = false">Настройки</BaseButton><BaseButton :variant="mobilePreview ? 'primary' : 'secondary'" :aria-pressed="mobilePreview" @click="mobilePreview = true">Предпросмотр</BaseButton></div>
        <form id="catalog-template-form" ref="templateForm" class="editor-content catalog-template-form" @submit.prevent="saveTemplate">
          <fieldset class="catalog-fields" :disabled="busy">
            <label class="field">Код шаблона<input v-model="template.id" class="ui-input" :disabled="!templateNew || busy" required pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="64" placeholder="Например, birthday-classic"></label>
            <label class="field">Категория<select v-model="template.category_id" class="ui-input" :disabled="!templateNew || busy" required><option v-for="item in catalog.categories" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
            <label class="field">Название шаблона<input v-model="template.content.label" class="ui-input" required maxlength="80" placeholder="Название для каталога"></label>
            <label class="field">Заголовок открытки<input v-model="template.content.title" class="ui-input" required maxlength="120" placeholder="Например, С днём рождения!"></label>
            <label class="field">Текст по умолчанию<textarea v-model="template.content.message" class="ui-input" required maxlength="240" rows="3" placeholder="Напишите текст открытки" /></label>
            <fieldset class="scenario-options"><legend>Доступные темы</legend><BaseSwitch v-for="theme in baseThemes" :key="theme" :model-value="template.content.themes.includes(theme)" :label="themeLabels[theme]" :disabled="busy || (template.content.themes.length === 1 && template.content.themes.includes(theme))" @update:model-value="toggleTheme(theme)" /></fieldset>
            <label class="field">Тема по умолчанию<select v-model="template.content.default_theme" class="ui-input"><option v-for="theme in template.content.themes" :key="theme" :value="theme">{{ themeLabels[theme] }}</option></select></label>
            <fieldset class="scenario-options catalog-colors">
              <legend>Цвета шаблона</legend>
              <BaseSwitch v-model="paletteEnabled" label="Своя палитра шаблона" :disabled="busy" />
              <p v-if="!paletteEnabled" class="demo-note">Открытка окрашивается в цвета выбранных тем. Включите палитру, чтобы задать главный цвет, фон и текст шаблона.</p>
              <template v-else-if="template.content.colors">
                <div class="color-grid">
                  <BaseColorPicker v-model="template.content.colors.accent" label="Главный цвет" />
                  <BaseColorPicker v-model="template.content.colors.surface" label="Фон открытки" />
                  <BaseColorPicker v-model="template.content.colors.ink" label="Текст открытки" />
                </div>
                <p v-if="paletteInvalid" class="color-warning" role="status">Контраст слишком низкий: текст должен читаться на фоне (не ниже 4,5:1), главный цвет — отличаться от фона (не ниже 3:1).</p>
                <BaseButton variant="secondary" :disabled="busy" @click="resetPalette">Взять цвета темы</BaseButton>
              </template>
            </fieldset>
            <label class="field">Анимация<select v-model="template.content.animation" class="ui-input"><option v-for="animation in allAnimations" :key="animation" :value="animation">{{ animationLabels[animation] }}</option></select></label>
            <fieldset v-if="template.content.background" class="editor-content">
              <legend>Фоновые эффекты шаблона</legend>
              <BaseSwitch v-for="effect in effects" :key="effect" :model-value="template.content.background.effects.includes(effect)" :label="effectLabels[effect]" :disabled="busy || effect === 'none'" @update:model-value="toggleEffect(effect)" />
              <div v-for="(effect, index) in template.content.background.effects" :key="effect" class="row"><span>{{ effectLabels[effect] }}</span><BaseButton icon-only variant="ghost" :disabled="index === 0" :aria-label="'Переместить вверх: ' + effectLabels[effect]" title="Переместить вверх" @click="moveEffect(index, -1)"><ArrowUp :size="16" aria-hidden="true" /></BaseButton><BaseButton icon-only variant="ghost" :disabled="index === template.content.background.effects.length - 1" :aria-label="'Переместить вниз: ' + effectLabels[effect]" title="Переместить вниз" @click="moveEffect(index, 1)"><ArrowDown :size="16" aria-hidden="true" /></BaseButton></div>
              <label class="field">Максимальная плотность<input v-model.number="template.content.background.max_density" type="number" min="1" max="3" required class="ui-input" placeholder="3" @change="clampPolicy"></label>
              <label class="field">Максимальная скорость<input v-model.number="template.content.background.max_speed" type="number" min="1" max="3" required class="ui-input" placeholder="3" @change="clampPolicy"></label>
              <label class="field">Максимальная непрозрачность (%)<input v-model.number="template.content.background.max_opacity" type="number" min="20" max="80" required class="ui-input" placeholder="80" @change="clampPolicy"></label>
              <BackgroundEditor v-model="template.content.background.default" :policy="template.content.background" />
            </fieldset>
            <label class="field">Сценарий<select v-model="template.content.mode" class="ui-input"><option value="greeting">Поздравление</option><option value="invitation">Приглашение</option></select></label>
            <p v-if="template.content.mode === 'invitation'">После согласия все детали встречи выбирает получатель. Порядок вопросов един для всех приглашений.</p>
          </fieldset>
          <details v-if="!templateNew" class="catalog-history">
            <summary class="ui-disclosure-summary"><ChevronRight class="ui-disclosure-icon" :size="16" aria-hidden="true" /><span>История версий ({{ history.total }})</span></summary>
            <p v-if="historyLoading" role="status">Загрузка версий…</p>
            <template v-else-if="historyError">
              <BaseNotice kind="error">Не удалось загрузить версии.</BaseNotice>
              <BaseButton variant="secondary" :disabled="busy" @click="loadHistory">Повторить загрузку</BaseButton>
            </template>
            <p v-else-if="!history.items.length" class="demo-note">Сохранённых версий пока нет.</p>
            <div v-for="version in history.items" :key="version.version" class="admin-record"><div><strong>Версия {{ version.version }}</strong><small>{{ version.content.title }}</small></div><span>{{ template.published_version === version.version ? 'Опубликована' : 'Архив' }}</span></div>
            <BasePagination v-bind="historyPaging" :total="history.total" :disabled="busy || historyLoading || historyError" label="Страницы версий" @change="Object.assign(historyPaging, $event); loadHistory()" />
          </details>
        </form>
        <aside class="catalog-preview"><h3>Предпросмотр</h3><InvitationCard v-if="preview" :draft="preview" /></aside>
      </div>
      <template #footer>
        <template v-if="templateOpen && template">
          <BaseNotice v-if="editorError" kind="error">{{ editorError }}</BaseNotice>
          <BaseNotice v-if="editorSuccess" kind="success">{{ editorSuccess }}</BaseNotice>
          <template v-if="discard">
            <p role="alert">Закрыть без сохранения изменений?</p>
            <div class="catalog-actions ui-action-group"><BaseButton variant="secondary" @click="discard = false">Продолжить редактирование</BaseButton><BaseButton @click="closeEditor('template')">Не сохранять</BaseButton></div>
          </template>
          <template v-else>
            <p class="demo-note">{{ dirty ? 'Сохраните черновик перед публикацией.' : 'Публикуется сохранённая версия.' }}</p>
            <div class="catalog-actions ui-action-group">
              <BaseButton variant="secondary" :disabled="busy" @click="requestClose('template')">Закрыть шаблон</BaseButton>
              <BaseButton :loading="busy" @click="submitTemplateForm">Сохранить черновик</BaseButton>
              <BaseButton v-if="!templateNew" variant="secondary" :disabled="busy || dirty" @click="publication('publish')">Опубликовать сохранённый черновик</BaseButton>
              <BaseButton v-if="template.published_version" variant="ghost" :disabled="busy || dirty" @click="publication('unpublish')">Снять с публикации</BaseButton>
            </div>
          </template>
        </template>
      </template>
    </BaseDialog>
  </main>
</template>

<style scoped>
.catalog-lists { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 410px), 1fr)); gap: 16px; align-items: start; }
.catalog-panel { display: grid; gap: 10px; min-width: 0; }
.catalog-list-heading { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.catalog-list-title { display: inline-flex; align-items: baseline; gap: 6px; }
.catalog-list-heading h2 { font-size: 1.1rem; }
.catalog-list-heading small { color: var(--muted); font-size: .8rem; font-weight: 500; }
.catalog-rows { display: grid; min-width: 0; }
.catalog-record { flex-wrap: wrap; }
.catalog-record > div { flex: 1 1 100px; }
.category-chip { width: 36px; height: 36px; flex: none; display: grid; place-items: center; border-radius: 12px; background: color-mix(in srgb, var(--brand-primary) 12%, white); color: var(--brand-ink, var(--brand-primary)); }
.status-chip { flex: none; align-self: center; padding: 3px 10px; border-radius: 999px; font-size: .72rem; font-weight: 650; white-space: nowrap; }
.status-chip[data-tone="ok"] { color: #28583c; background: #e9f5ed; }
.status-chip[data-tone="info"] { color: #344b68; background: #edf3fa; }
.status-chip[data-tone="muted"] { color: var(--ink); background: color-mix(in srgb, var(--muted) 14%, white); }
.catalog-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 158px), 1fr)); gap: 10px; min-width: 0; }
.catalog-tile { display: grid; gap: 8px; align-content: start; min-width: 0; padding: 8px; border: 1px solid var(--line); border-radius: var(--ui-control-radius); background: var(--surface); color: inherit; font: inherit; text-align: left; cursor: pointer; }
.catalog-tile:hover { border-color: color-mix(in srgb, var(--brand-primary) 45%, var(--line)); }
.catalog-tile:disabled { opacity: var(--ui-disabled-opacity); cursor: default; }
.catalog-tile-body { display: grid; gap: 2px; min-width: 0; }
.catalog-tile-body strong, .catalog-tile-body small { overflow-wrap: anywhere; }
.catalog-tile-body small { color: var(--muted); }
.catalog-tile-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; }
.catalog-tile-foot small { color: var(--muted); font-size: .72rem; overflow-wrap: anywhere; }
.catalog-colors { gap: 10px; }
.color-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 236px), 1fr)); gap: 14px; }
.color-warning { color: #8b2535; background: #fcebee; border-radius: 10px; padding: 8px 10px; font-size: .82rem; margin: 0; }
.catalog-fields { display: grid; gap: 12px; border: 0; padding: 0; min-width: 0; }
.catalog-fields:disabled { opacity: var(--ui-disabled-opacity); }
.catalog-template-layout { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); gap: 20px; align-items: start; min-width: 0; }
.catalog-template-layout > * { min-width: 0; }
.catalog-preview { display: grid; gap: 10px; position: sticky; top: 0; }
.catalog-mobile-tabs { display: none; }
.catalog-history { border-top: 1px solid var(--line); padding-top: 12px; }
.catalog-history summary { cursor: pointer; font-weight: 650; }
.catalog-actions { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
.catalog-actions > * { max-width: 100%; }
@media (max-width: 900px) {
  .catalog-template-layout { grid-template-columns: minmax(0, 1fr); }
  .catalog-mobile-tabs { display: flex; gap: 8px; }
  .catalog-mobile-tabs > * { flex: 1; }
  .catalog-preview { position: static; }
  .catalog-template-layout[data-preview=false] .catalog-preview,
  .catalog-template-layout[data-preview=true] .catalog-template-form { display: none; }
}
@media (max-width: 600px) {
  .catalog-actions > * { flex: 1 1 130px; }
  .catalog-list-heading > button { width: 100%; }
}
</style>
