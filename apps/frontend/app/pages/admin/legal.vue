<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AdminPage } from '#shared/types/admin'
import type { LegalInput, LegalRevision, LegalSlug } from '#shared/types/legal'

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
function paste(event: ClipboardEvent) {
  event.preventDefault()
  const value = event.clipboardData?.getData('text/plain') ?? ''
  command('insertText', value)
}
function formatDate(value: string) { return new Date(value).toLocaleString('ru-RU') }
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
  } catch { error.value = 'Не удалось сохранить черновик. Проверьте поля и размер текста.' }
  finally { busy.value = false }
}
async function publish() {
  if (!selected.value || selected.value.published_at || dirty.value || busy.value) return
  busy.value = true; error.value = ''; saved.value = ''
  try {
    const item = await $fetch<LegalRevision>('/api/admin/legal/' + slug.value + '/' + selected.value.id + '/publish', { method: 'POST' })
    history.value = history.value.map(row => row.id === item.id ? item : row)
    chooseRevision(item, true)
    publishDialog.value = false
    saved.value = 'Редакция опубликована.'
  } catch { error.value = 'Не удалось опубликовать редакцию.' }
  finally { busy.value = false }
}
onMounted(() => load())
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader title="Юридические документы" description="Редактирование, черновики, публикация и история редакций.">
      <template #actions><BaseButton icon-only variant="secondary" :loading="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template>
    </AdminPageHeader>
    <div class="legal-tabs">
      <BaseButton v-for="item in documents" :key="item.slug" variant="secondary" :aria-pressed="slug === item.slug" :disabled="busy" @click="changeDocument(item.slug)">{{ item.label }}</BaseButton>
    </div>
    <BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice>
    <BaseButton v-if="listError" variant="secondary" :disabled="busy" @click="load">Повторить загрузку</BaseButton>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="saved" kind="success">{{ saved }}</BaseNotice>
    <p v-if="busy" role="status">Обработка…</p>
    <section v-if="loaded" class="editor-panel editor-content legal-editor" :inert="busy">
      <label class="field">Заголовок<input v-model="form.title" class="ui-input" maxlength="200" placeholder="Название документа"></label>
      <label class="field">Дата вступления в силу<input v-model="form.effective_on" class="ui-input" type="date"></label>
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
        <div ref="editor" class="legal-rich-editor" contenteditable="true" role="textbox" aria-label="Текст документа" aria-multiline="true" @input="updateBody" @keyup="captureSelection" @mouseup="captureSelection" @blur="captureSelection" @paste="paste" @drop.prevent />
        <small>Доступны переменные [[brand]], [[tariff]], [[addons]] — значения подставляются из настроек сервиса.</small>
      </div>
      <div class="legal-actions">
        <BaseButton :disabled="busy || !form.title || !form.effective_on" @click="save">Сохранить черновик</BaseButton>
        <BaseButton variant="secondary" :disabled="busy || dirty || !selected || !!selected.published_at" @click="publishDialog = true">Опубликовать редакцию</BaseButton>
        <NuxtLink :to="'/' + slug" target="_blank">Публичная страница ↗</NuxtLink>
      </div>
    </section>
    <section v-if="loaded" class="editor-panel editor-content">
      <h2>История редакций</h2>
      <p v-if="!busy && !listError && !history.length">Редакций пока нет.</p>
      <article v-for="item in history" :key="item.id" class="admin-record">
        <div><strong>{{ item.title }}</strong><small>{{ formatDate(item.created_at) }} · {{ item.published_at ? 'Опубликована' : 'Черновик' }} · с {{ item.effective_on }}</small></div>
        <BaseButton variant="secondary" :disabled="busy" @click="chooseRevision(item)">Открыть</BaseButton>
      </article>
      <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="busy || !!listError" label="Страницы редакций" @change="offset = $event.offset; pageSize = $event.limit; load()" />
    </section>
    <BaseDialog v-model="publishDialog" title="Публикация редакции" :close-disabled="busy">
      <p>Опубликовать выбранную редакцию с датой вступления в силу {{ form.effective_on }}?</p>
      <BaseButton :loading="busy" @click="publish">Подтвердить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="publishDialog = false">Отмена</BaseButton>
    </BaseDialog>
  </main>
</template>

<style scoped>
.legal-tabs,.legal-tools,.legal-actions,.legal-link{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}.legal-tabs button[aria-pressed=true]{border-color:var(--brand-primary);color:var(--brand-primary)}.legal-editor{margin-block:16px}.legal-tools button{border:1px solid var(--line);border-radius:8px;padding:7px 10px;background:var(--surface);cursor:pointer}.legal-link input{flex:1;min-width:160px}.legal-rich-editor{min-height:320px;max-height:65dvh;overflow:auto;border:1px solid var(--line);border-radius:12px;padding:16px;background:var(--surface);line-height:1.65;overflow-wrap:anywhere}.legal-rich-editor :deep(h2){font-size:1.3rem;font-weight:750;margin:16px 0 6px}.legal-rich-editor :deep(h3){font-size:1.1rem;font-weight:700}.legal-rich-editor :deep(ul){list-style:disc;padding-left:22px}.legal-rich-editor :deep(ol){list-style:decimal;padding-left:22px}.legal-rich-editor :deep(table){width:100%;border-collapse:collapse}.legal-rich-editor :deep(th),.legal-rich-editor :deep(td){border:1px solid var(--line);padding:6px}.legal-rich-editor :deep(a){text-decoration:underline;color:var(--brand-primary)}
</style>
