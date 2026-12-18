<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import LegalArticle from '~/components/layout/LegalArticle.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AdminPage } from '#shared/types/admin'
import type { LegalInput, LegalIssues, LegalPreview, LegalRefreshResult, LegalRevision, LegalSlug, LegalVariable } from '#shared/types/legal'
import { problemText } from '#shared/utils/errors'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Юридические документы' })
const documents: { slug: LegalSlug, label: string }[] = [
  { slug: 'offer', label: 'Публичная оферта' },
  { slug: 'privacy', label: 'Конфиденциальность' },
  { slug: 'consent', label: 'Согласие на обработку данных' },
  { slug: 'cookies', label: 'Политика cookies' },
]
const slug = ref<LegalSlug>('offer')
const history = ref<LegalRevision[]>([])
const total = ref(0)
const offset = ref(0)
const pageSize = ref(15)
const selected = ref<LegalRevision | null>(null)
const editor = useTemplateRef<HTMLElement>('editor')
const form = reactive<LegalInput>({ title: '', notice: '', body: '', effective_on: new Date().toISOString().slice(0, 10) })
const busy = ref(false)
const loaded = ref(false)
const listError = ref('')
const error = ref('')
const saved = ref('')
const publishDialog = ref(false)
const previewDialog = ref(false)
const previewResult = ref<LegalPreview>()
const publishError = ref('')
const variables = ref<LegalVariable[]>([])
const variablesOpen = ref(false)
const variableQuery = ref('')
const variablesError = ref('')
const variablesLoading = ref(false)
const pasteBusy = ref(false)
const refreshOpen = ref(false)
const refreshBusy = ref(false)
const refreshResult = ref<LegalRefreshResult | null>(null)
const refreshError = ref('')
const refreshLabels: Record<LegalSlug, string> = {
  offer: 'Публичная оферта',
  privacy: 'Конфиденциальность',
  consent: 'Согласие на обработку данных',
  cookies: 'Политика cookies',
}
async function runRefresh() {
  if (refreshBusy.value) return
  refreshBusy.value = true
  refreshError.value = ''
  refreshResult.value = null
  try {
    refreshResult.value = await $fetch<LegalRefreshResult>('/api/admin/legal/refresh-all', { method: 'POST' })
  } catch (caught) {
    refreshError.value = problemText((caught as { data?: { detail?: unknown } }).data?.detail) || 'Не удалось обновить документы. Попробуйте ещё раз.'
  } finally {
    refreshBusy.value = false
  }
}
function refreshWarnings() {
  const warnings: string[] = []
  for (const item of refreshResult.value?.items ?? []) {
    if (item.status !== 'published') continue
    if (!item.uses_tariff) warnings.push(refreshLabels[item.slug] + ': цена набрана в тексте вручную, без переменной «Тарифы публикации» — при перепубликации она не изменится.')
    if (!item.uses_addons) warnings.push(refreshLabels[item.slug] + ': список услуг набран в тексте вручную, без переменной «Дополнительные услуги».')
  }
  return warnings
}
const groups = computed(() => {
  const query = variableQuery.value.trim().toLocaleLowerCase('ru')
  const result = new Map<string, LegalVariable[]>()
  for (const variable of variables.value) {
    if (query && ![variable.id, variable.label, variable.description].some(text => text.toLocaleLowerCase('ru').includes(query))) continue
    result.set(variable.category, [...(result.get(variable.category) ?? []), variable])
  }
  return [...result.entries()]
})
const baseline = ref('')
const dirty = computed(() => loaded.value && JSON.stringify(form) !== baseline.value)
const canLeave = useUnsavedChanges(() => dirty.value)
function markClean() {
  form.body = editor.value?.innerHTML ?? form.body
  baseline.value = JSON.stringify(form)
}
const link = ref('')
let selection: Range | null = null

function updateBody() { form.body = editor.value?.innerHTML ?? '' }
function captureSelection() {
  const current = window.getSelection()
  if (current?.rangeCount && editor.value?.contains(current.anchorNode) && editor.value.contains(current.focusNode)) selection = current.getRangeAt(0).cloneRange()
}
function restoreSelection() {
  editor.value?.focus()
  if (!selection || !editor.value?.contains(selection.commonAncestorContainer)) return
  const current = window.getSelection()
  current?.removeAllRanges()
  current?.addRange(selection)
}
function command(name: string, value?: string) {
  if (!editor.value) return
  restoreSelection()
  document.execCommand(name, false, value)
  captureSelection()
  updateBody()
}
function insertLink() {
  const url = link.value.trim()
  if (!/^(https?:\/\/|mailto:|\/(?!\/)|#)/i.test(url) || /[\s\\]/.test(url)) { error.value = 'Введите безопасный адрес ссылки.'; return }
  command('createLink', url)
  link.value = ''
}
async function paste(event: ClipboardEvent) {
  event.preventDefault()
  if (pasteBusy.value || busy.value) return
  const html = event.clipboardData?.getData('text/html')
  const value = event.clipboardData?.getData('text/plain') ?? ''
  if (!html) { command('insertText', value); return }
  captureSelection()
  const pendingSelection = selection
  const source = form.body
  const target = editor.value
  pasteBusy.value = true
  let safe = ''
  try { safe = (await $fetch<{ body: string }>('/api/admin/legal-html', { method: 'POST', body: { body: html } })).body }
  catch { /* Fall back to inserting the clipboard's plain text. */ }
  finally { pasteBusy.value = false }
  if (target !== editor.value || source !== form.body || document.activeElement !== target) return
  selection = pendingSelection
  command(safe ? 'insertHTML' : 'insertText', safe || value)
}
async function loadVariables() {
  if (variablesLoading.value) return
  variablesError.value = ''; variablesLoading.value = true
  try { variables.value = await $fetch<LegalVariable[]>('/api/admin/legal-variables') }
  catch { variablesError.value = 'Не удалось получить переменные. Закройте список и попробуйте снова.' }
  finally { variablesLoading.value = false }
}
function toggleVariables() {
  variablesOpen.value = !variablesOpen.value
  if (variablesOpen.value) void loadVariables()
}
function insertVariable(variable: LegalVariable) {
  variablesOpen.value = false
  command('insertText', '[[' + variable.id + ']]')
}
function issueText(issues: Partial<LegalIssues>) {
  return [
    issues.unknown?.length && 'Неизвестные переменные: ' + issues.unknown.join(', ') + '.',
    issues.invalid_links?.length && 'Переменные можно вставлять в текст, но не в адрес ссылки.',
    issues.split_tokens?.length && 'Форматирование разделило переменную. Вставьте её целиком: ' + issues.split_tokens.join(', ') + '.',
    issues.missing?.length && 'Заполните или исправьте реквизиты: ' + issues.missing.map(key => variables.value.find(item => item.id === key)?.label ?? key).join(', ') + '.',
  ].filter(Boolean).join(' ')
}
async function check(publishing = false) {
  if (busy.value || !form.title || !form.body || !form.effective_on) return
  const trigger = document.activeElement
  let checked = false
  busy.value = true; error.value = ''; publishError.value = ''
  try {
    const result = await $fetch<LegalPreview>('/api/admin/legal/' + slug.value + '/preview', { method: 'POST', body: { ...form } })
    previewResult.value = result
    checked = true
  } catch { error.value = 'Не удалось проверить документ. Проверьте поля и размер текста.' }
  finally { busy.value = false }
  if (!checked || !previewResult.value) return
  await nextTick()
  if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true })
  if (publishing && !issueText(previewResult.value)) publishDialog.value = true
  else previewDialog.value = true
}
async function useTemplate() {
  if (busy.value || !canLeave()) return
  busy.value = true; error.value = ''; saved.value = ''
  try {
    const template = await $fetch<LegalInput>('/api/admin/legal/' + slug.value + '/template')
    selected.value = null
    Object.assign(form, template)
    if (editor.value) editor.value.innerHTML = template.body
    selection = null
  } catch { error.value = 'Не удалось загрузить шаблон.' }
  finally { busy.value = false }
}
function formatDate(value: string) { return new Date(value).toLocaleString('ru-RU') }
function formatEffective(value: string) { return new Date(value).toLocaleDateString('ru-RU', { timeZone: 'UTC' }) }
function chooseRevision(item: LegalRevision, force = false) {
  if (!force && !canLeave()) return
  selected.value = item
  form.title = item.title; form.notice = item.notice; form.body = item.body; form.effective_on = item.effective_on
  selection = null
  if (editor.value) editor.value.innerHTML = item.body
  markClean(); saved.value = ''; error.value = ''
}
async function loadHistory() {
  listError.value = ''
  try {
    const url = '/api/admin/legal/' + slug.value
    const query = { offset: offset.value, limit: pageSize.value, include_total: true }
    let result = await $fetch<AdminPage<LegalRevision>>(url, { query })
    if (offset.value > 0 && offset.value >= result.total) {
      offset.value = Math.max(0, Math.floor((result.total - 1) / pageSize.value) * pageSize.value)
      if (result.total) result = await $fetch<AdminPage<LegalRevision>>(url, { query: { ...query, offset: offset.value } })
    }
    history.value = result.items
    total.value = result.total
  } catch { listError.value = 'Не удалось загрузить редакции.' }
}
async function load() {
  if (busy.value) return
  busy.value = true
  try {
    await loadHistory()
    if (!loaded.value && !listError.value) {
      selected.value = history.value[0] ?? null
      form.title = selected.value?.title ?? documents.find(item => item.slug === slug.value)!.label
      form.notice = selected.value?.notice ?? ''
      form.body = selected.value?.body ?? ''
      form.effective_on = selected.value?.effective_on ?? new Date().toISOString().slice(0, 10)
      selection = null
      loaded.value = true
      await nextTick()
      if (editor.value) editor.value.innerHTML = form.body
      markClean()
    }
  }
  finally { busy.value = false }
}
async function changeDocument(value: LegalSlug) {
  if (busy.value || value === slug.value) return
  if (!canLeave()) return
  slug.value = value; offset.value = 0; loaded.value = false; selected.value = null; history.value = []; total.value = 0
  variablesOpen.value = false
  saved.value = ''; error.value = ''
  await load()
}
async function save() {
  if (busy.value) return
  busy.value = true; error.value = ''; saved.value = ''
  try {
    const item = await $fetch<LegalRevision>('/api/admin/legal/' + slug.value, { method: 'POST', body: { ...form, body: editor.value?.innerHTML ?? form.body } })
    offset.value = 0
    chooseRevision(item, true)
    saved.value = 'Новая редакция сохранена как черновик.'
    await loadHistory()
  } catch (caught) {
    const detail = (caught as { data?: { detail?: Partial<LegalIssues> } }).data?.detail
    error.value = (detail && issueText(detail)) || 'Не удалось сохранить черновик. Проверьте поля и размер текста.'
  }
  finally { busy.value = false }
}
async function publish() {
  if (!selected.value || selected.value.published_at || dirty.value || busy.value || !previewResult.value) return
  busy.value = true; error.value = ''; saved.value = ''; publishError.value = ''
  try {
    const item = await $fetch<LegalRevision>('/api/admin/legal/' + slug.value + '/' + selected.value.id + '/publish', { method: 'POST', body: { fingerprint: previewResult.value.fingerprint } })
    history.value = history.value.map(row => row.id === item.id ? item : row)
    chooseRevision(item, true)
    publishDialog.value = false
    saved.value = 'Редакция опубликована.'
  } catch (caught) {
    const result = caught as { statusCode?: number, data?: { detail?: Partial<LegalIssues> } }
    const detail = result.data?.detail
    publishError.value = result.statusCode === 409
      ? 'Значения изменились. Закройте окно и проверьте документ ещё раз.'
      : (detail && issueText(detail)) || 'Не удалось опубликовать редакцию.'
  }
  finally { busy.value = false }
}
onMounted(() => { void load(); void loadVariables() })
onMounted(() => document.addEventListener('selectionchange', captureSelection))
onBeforeUnmount(() => document.removeEventListener('selectionchange', captureSelection))
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader
      title="Юридические документы"
      description="Готовьте черновики и публикуйте отдельные неизменяемые редакции."
      :refresh="load"
      :refreshing="busy"
      refresh-label="Обновить"
    >
      <template #actions>
        <NuxtLink class="back-link" to="/admin/legal-variables">Переменные документов</NuxtLink>
        <BaseButton variant="secondary" @click="refreshOpen = true">Обновить все документы</BaseButton>
      </template>
    </AdminPageHeader>
    <BaseNotice v-if="refreshError" kind="error">{{ refreshError }}</BaseNotice>
    <BaseNotice v-if="refreshResult" :kind="refreshResult.items.some(item => item.status === 'failed') ? 'error' : 'success'">
      <ul class="refresh-summary">
        <li v-for="item in refreshResult.items" :key="item.slug">
          {{ refreshLabels[item.slug] }}: {{ item.status === 'published' ? 'опубликована сегодняшней датой' : 'не обновлена' }}
          <template v-if="item.detail"> — {{ item.detail }}</template>
        </li>
      </ul>
      <p v-for="warning in refreshWarnings()" :key="warning">{{ warning }}</p>
      <p v-if="refreshResult.items.every(item => item.status === 'published')">Все документы перепубликованы с текущими ценами и реквизитами; дата вступления в силу — сегодняшняя (UTC).</p>
    </BaseNotice>
    <div class="legal-tabs">
      <BaseButton v-for="item in documents" :key="item.slug" variant="secondary" :aria-pressed="slug === item.slug" :disabled="busy" @click="changeDocument(item.slug)">{{ item.label }}</BaseButton>
    </div>
    <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
    <BaseButton v-if="listError" variant="secondary" :disabled="busy" @click="load">Повторить загрузку</BaseButton>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="saved" kind="success">{{ saved }}</BaseNotice>
    <p v-if="busy" role="status">Обработка…</p>
    <section v-if="loaded" class="editor-panel editor-content legal-editor" :inert="busy">
      <div class="legal-actions">
        <BaseButton variant="secondary" @click="useTemplate">Загрузить коммерческий шаблон</BaseButton>
        <NuxtLink class="back-link" to="/admin/executor">Реквизиты исполнителя</NuxtLink>
      </div>
      <label class="field">Заголовок<input v-model="form.title" class="ui-input" maxlength="200" placeholder="Название документа"></label>
      <label class="field">Дата вступления в силу<input v-model="form.effective_on" class="ui-input" type="date"><span class="field-hint">Дата действует с 00:00 по серверному времени (UTC). Чтобы все документы сразу заработали со свежими ценами, используйте «Обновить все документы».</span></label>
      <label class="field">Предупреждение / статус документа<textarea v-model="form.notice" class="ui-input" rows="3" maxlength="4000" placeholder="Дополнительная информация (необязательно)" /></label>
      <div class="field">
        <span class="field-label">Содержание</span>
        <div class="legal-tools" role="toolbar" aria-label="Форматирование документа">
          <button type="button" @mousedown.prevent @click="command('formatBlock', 'p')">Текст</button>
          <button type="button" @mousedown.prevent @click="command('formatBlock', 'h2')">H2</button>
          <button type="button" @mousedown.prevent @click="command('formatBlock', 'h3')">H3</button>
          <button type="button" @mousedown.prevent @click="command('bold')"><strong>Ж</strong></button>
          <button type="button" @mousedown.prevent @click="command('italic')"><i>К</i></button>
          <button type="button" @mousedown.prevent @click="command('underline')"><u>Ч</u></button>
          <button type="button" @mousedown.prevent @click="command('insertUnorderedList')">• Список</button>
          <button type="button" @mousedown.prevent @click="command('insertOrderedList')">1. Список</button>
          <button type="button" @mousedown.prevent @click="command('insertHTML', '<table><tbody><tr><th>Заголовок</th><th>Заголовок</th></tr><tr><td>Текст</td><td>Текст</td></tr></tbody></table><p><br></p>')">Таблица</button>
          <button type="button" @mousedown.prevent @click="command('formatBlock', 'blockquote')">Цитата</button>
          <button type="button" @mousedown.prevent @click="command('undo')">Отменить</button>
        </div>
        <div class="legal-link"><input v-model="link" class="ui-input" placeholder="https://…" aria-label="Адрес ссылки"><button type="button" class="ui-button ui-button--secondary" @click="insertLink">Вставить ссылку</button></div>
        <BaseButton variant="secondary" :aria-expanded="variablesOpen" aria-controls="legal-variables" @mousedown.prevent @click="toggleVariables">Вставить переменную</BaseButton>
        <div v-if="variablesOpen" id="legal-variables" class="legal-variables">
          <BaseField v-model="variableQuery" label="Поиск переменных" placeholder="Например, ИНН" />
          <p v-if="variablesLoading" role="status">Загружаем переменные…</p>
          <BaseNotice v-else-if="variablesError" kind="error">{{ variablesError }}</BaseNotice>
          <p v-else-if="!groups.length">Ничего не найдено.</p>
          <section v-for="[category, items] in groups" :key="category">
            <h3>{{ category }}</h3>
            <ul>
              <li v-for="variable in items" :key="variable.id">
                <BaseButton variant="secondary" :title="variable.description" @mousedown.prevent @click="insertVariable(variable)">{{ variable.label }}</BaseButton>
                <span><code>[[{{ variable.id }}]]</code> · {{ variable.value ?? (variable.required ? 'Нужно заполнить' : variable.absent) }}</span>
              </li>
            </ul>
          </section>
        </div>
        <div ref="editor" class="legal-rich-editor" contenteditable="true" role="textbox" aria-label="Текст документа" aria-multiline="true" :aria-busy="pasteBusy" @input="updateBody" @paste="paste" @drop.prevent />
      </div>
      <div class="legal-actions ui-action-group">
        <BaseButton :disabled="busy || !form.title || !form.effective_on" @click="save">Сохранить черновик</BaseButton>
        <BaseButton variant="secondary" :disabled="busy || pasteBusy || !form.body" @click="check()">Предпросмотр и проверка</BaseButton>
        <BaseButton variant="secondary" :disabled="busy || pasteBusy || dirty || !selected || !!selected.published_at" @click="check(true)">Опубликовать редакцию</BaseButton>
        <NuxtLink :to="'/' + slug" target="_blank">Публичная страница ↗</NuxtLink>
      </div>
    </section>
    <section v-if="loaded" class="editor-panel editor-content">
      <h2>История редакций</h2>
      <p v-if="!busy && !listError && !history.length">Редакций пока нет.</p>
      <article v-for="item in history" :key="item.id" class="admin-record">
        <div><strong>{{ item.title }}</strong><small>{{ formatDate(item.created_at) }} · {{ item.published_at ? 'Опубликована' : 'Черновик' }} · с {{ formatEffective(item.effective_on) }}</small></div>
        <div class="legal-actions">
          <BaseButton variant="secondary" :disabled="busy" @click="chooseRevision(item)">Открыть</BaseButton>
          <NuxtLink v-if="item.published_at && item.effective_on <= new Date().toISOString().slice(0, 10)" :to="{ path: '/' + slug, query: { revision: item.id } }" target="_blank">Опубликованный текст ↗</NuxtLink>
        </div>
      </article>
      <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="busy || !!listError" label="Страницы редакций" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="publishDialog" title="Публикация редакции" :close-disabled="busy">
      <p>Опубликовать выбранную редакцию с датой вступления в силу {{ formatEffective(form.effective_on) }}?</p>
      <BaseNotice v-if="publishError" kind="error">{{ publishError }}</BaseNotice>
      <template #footer>
        <BaseButton :loading="busy" @click="publish">Подтвердить</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="publishDialog = false">Отмена</BaseButton>
      </template>
    </BaseDialog>
    <BaseDialog v-model="previewDialog" title="Предпросмотр и проверка" size="wide">
      <template v-if="previewResult">
        <BaseNotice v-if="issueText(previewResult)" kind="error">{{ issueText(previewResult) }} <NuxtLink v-if="previewResult.missing.length" class="back-link" to="/admin/executor">Реквизиты исполнителя</NuxtLink></BaseNotice>
        <BaseNotice v-else kind="success">Проверка пройдена. При публикации значения будут зафиксированы.</BaseNotice>
        <LegalArticle :document="previewResult.document" />
      </template>
    </BaseDialog>
    <BaseDialog v-model="refreshOpen" title="Обновить все документы" :close-disabled="refreshBusy">
      <p>Все четыре документа будут перепубликованы новыми редакциями: цены, реквизиты и переменные подставятся текущими, дата вступления в силу — сегодняшняя по серверному времени (UTC), поэтому документы заработают сразу.</p>
      <p>Документы с ошибками проверки (неизвестные переменные, незаполненные реквизиты) останутся в текущем виде.</p>
      <template #footer>
        <BaseButton :loading="refreshBusy" @click="runRefresh">Обновить</BaseButton>
        <BaseButton variant="secondary" :disabled="refreshBusy" @click="refreshOpen = false">Отмена</BaseButton>
      </template>
    </BaseDialog>
  </main>
</template>

<style scoped>
.legal-tabs,.legal-tools,.legal-actions,.legal-link{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}.legal-tabs button[aria-pressed=true]{border-color:var(--brand-primary);color:var(--brand-primary)}.legal-editor{margin-block:16px}.legal-tools button{border:1px solid var(--line);border-radius:8px;padding:7px 10px;background:var(--surface);cursor:pointer}.legal-link input{flex:1;min-width:160px}.legal-rich-editor{min-height:320px;max-height:65dvh;overflow:auto;border:1px solid var(--line);border-radius:12px;padding:16px;background:var(--surface);line-height:1.65;overflow-wrap:anywhere}.legal-rich-editor :deep(h2){font-size:1.3rem;font-weight:750;margin:16px 0 6px}.legal-rich-editor :deep(h3){font-size:1.1rem;font-weight:700}.legal-rich-editor :deep(ul){list-style:disc;padding-left:22px}.legal-rich-editor :deep(ol){list-style:decimal;padding-left:22px}.legal-rich-editor :deep(table){width:100%;border-collapse:collapse}.legal-rich-editor :deep(th),.legal-rich-editor :deep(td){border:1px solid var(--line);padding:6px}.legal-rich-editor :deep(a){text-decoration:underline;color:var(--brand-primary)}
</style>
<style scoped>
.legal-variables{max-height:min(480px,54dvh);overflow:auto;border:1px solid var(--line);border-radius:var(--ui-control-radius);padding:12px;display:grid;gap:12px}
.legal-variables h3{font-weight:750;margin-bottom:6px}
.legal-variables ul{display:grid;gap:6px}
.legal-variables li{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;overflow-wrap:anywhere}
.legal-variables li span{color:var(--muted);font-size:.875rem;min-width:0}
.refresh-summary{display:grid;gap:4px;margin:0;padding-left:18px}
</style>
