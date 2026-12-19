<script setup lang="ts">
import { ArrowDown, ArrowUp, Pencil, Plus, Trash2 } from '@lucide/vue'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import type { HomeFaqInput, HomeFaqItem } from '#shared/types/home-faq'
import { problemText } from '#shared/utils/errors'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Вопросы и ответы на главной' })

const items = ref<HomeFaqItem[]>([])
const loading = ref(false)
const error = ref('')
const saved = ref('')
const busyId = ref('')

async function load() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    items.value = await $fetch<HomeFaqItem[]>('/api/admin/home-faq')
  } catch {
    error.value = 'Не удалось получить вопросы. Попробуйте ещё раз.'
  } finally {
    loading.value = false
  }
}
onMounted(() => { void load() })

const editorOpen = ref(false)
const editorBusy = ref(false)
const editorError = ref('')
const editingId = ref<string | null>(null)
const draft = reactive<HomeFaqInput>({ question: '', answer: '', position: null, active: true })

function openCreate() {
  editingId.value = null
  Object.assign(draft, { question: '', answer: '', position: null, active: true })
  editorError.value = ''
  editorOpen.value = true
}
function openEdit(item: HomeFaqItem) {
  editingId.value = item.id
  Object.assign(draft, { question: item.question, answer: item.answer, position: item.position, active: item.active })
  editorError.value = ''
  editorOpen.value = true
}
async function saveDraft() {
  if (editorBusy.value) return
  const question = draft.question.trim()
  const answer = draft.answer.trim()
  if (!question || !answer) { editorError.value = 'Заполните вопрос и ответ.'; return }
  editorBusy.value = true
  editorError.value = ''
  const body: HomeFaqInput = { question, answer, position: draft.position, active: draft.active }
  try {
    if (editingId.value) {
      const updated = await $fetch<HomeFaqItem>('/api/admin/home-faq/' + editingId.value, { method: 'PUT', body })
      items.value = items.value.map(row => (row.id === updated.id ? updated : row))
      saved.value = 'Вопрос сохранён.'
    } else {
      const created = await $fetch<HomeFaqItem>('/api/admin/home-faq', { method: 'POST', body })
      items.value = [...items.value, created].sort((a, b) => a.position - b.position || a.id.localeCompare(b.id))
      saved.value = 'Вопрос добавлен.'
    }
    editorOpen.value = false
  } catch (caught) {
    const result = caught as { statusCode?: number, data?: { detail?: unknown } }
    editorError.value = result.statusCode === 409
      ? 'Достигнут лимит вопросов. Удалите ненужные пункты и повторите.'
      : problemText(result.data?.detail) || 'Не удалось сохранить вопрос. Попробуйте ещё раз.'
  } finally {
    editorBusy.value = false
  }
}

async function toggleActive(item: HomeFaqItem, active: boolean) {
  if (busyId.value) return
  busyId.value = item.id
  error.value = ''
  try {
    const updated = await $fetch<HomeFaqItem>('/api/admin/home-faq/' + item.id, {
      method: 'PUT',
      body: { question: item.question, answer: item.answer, position: item.position, active },
    })
    items.value = items.value.map(row => (row.id === updated.id ? updated : row))
    saved.value = active ? 'Вопрос показывается на сайте.' : 'Вопрос скрыт с сайта.'
  } catch {
    error.value = 'Не удалось изменить видимость вопроса. Попробуйте ещё раз.'
  } finally {
    busyId.value = ''
  }
}

async function move(item: HomeFaqItem, direction: -1 | 1) {
  if (busyId.value) return
  const index = items.value.findIndex(row => row.id === item.id)
  const neighbor = items.value[index + direction]
  if (neighbor === undefined) return
  busyId.value = item.id
  error.value = ''
  try {
    await $fetch('/api/admin/home-faq/' + item.id, {
      method: 'PUT',
      body: { question: item.question, answer: item.answer, position: neighbor.position, active: item.active },
    })
    await $fetch('/api/admin/home-faq/' + neighbor.id, {
      method: 'PUT',
      body: { question: neighbor.question, answer: neighbor.answer, position: item.position, active: neighbor.active },
    })
    saved.value = 'Порядок вопросов обновлён.'
    await load()
  } catch {
    error.value = 'Не удалось изменить порядок вопросов. Попробуйте ещё раз.'
    await load()
  } finally {
    busyId.value = ''
  }
}

const deleteOpen = ref(false)
const deleteBusy = ref(false)
const deleteTarget = ref<HomeFaqItem | null>(null)
function askDelete(item: HomeFaqItem) {
  deleteTarget.value = item
  deleteOpen.value = true
}
async function removeItem() {
  const target = deleteTarget.value
  if (!target || deleteBusy.value) return
  deleteBusy.value = true
  error.value = ''
  try {
    await $fetch('/api/admin/home-faq/' + target.id, { method: 'DELETE' })
    items.value = items.value.filter(row => row.id !== target.id)
    deleteOpen.value = false
    saved.value = 'Вопрос удалён.'
  } catch {
    error.value = 'Не удалось удалить вопрос. Попробуйте ещё раз.'
  } finally {
    deleteBusy.value = false
  }
}
</script>

<template>
  <main class="admin-page">
    <AdminPageHeader
      title="Вопросы и ответы"
      description="Блок «Частые вопросы» на главной странице: текст пунктов, их порядок и видимость."
      :refresh="load"
      :refreshing="loading"
      refresh-label="Обновить вопросы"
    >
      <template #actions>
        <NuxtLink class="back-link" to="/admin/branding">Настройки бренда</NuxtLink>
      </template>
    </AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="saved" kind="success">{{ saved }}</BaseNotice>
    <BaseNotice kind="info">Если активных вопросов нет или API недоступен, на главной показывается встроенный набор вопросов.</BaseNotice>
    <section class="editor-panel editor-content">
      <div class="faq-head">
        <h2>Вопросы главной страницы</h2>
        <BaseButton :disabled="loading || !!busyId" @click="openCreate"><Plus :size="17" aria-hidden="true" />Добавить вопрос</BaseButton>
      </div>
      <p v-if="!loading && !items.length && !error" class="muted">Вопросов пока нет — на сайте показывается встроенный набор.</p>
      <article v-for="(item, index) in items" :key="item.id" class="admin-record faq-record">
        <div class="faq-copy">
          <strong>{{ item.question }}</strong>
          <small>{{ item.answer }}</small>
          <small v-if="!item.active" class="faq-hidden">Скрыт с сайта</small>
        </div>
        <div class="faq-actions">
          <BaseSwitch :model-value="item.active" label="Показывать" :disabled="busyId === item.id" @update:model-value="toggleActive(item, $event)" />
          <BaseButton icon-only variant="secondary" :disabled="!!busyId || index === 0" :aria-label="'Переместить вопрос выше: ' + item.question" title="Переместить выше" @click="move(item, -1)"><ArrowUp :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton icon-only variant="secondary" :disabled="!!busyId || index === items.length - 1" :aria-label="'Переместить вопрос ниже: ' + item.question" title="Переместить ниже" @click="move(item, 1)"><ArrowDown :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton icon-only variant="secondary" :disabled="!!busyId" :aria-label="'Редактировать вопрос: ' + item.question" title="Редактировать" @click="openEdit(item)"><Pencil :size="16" aria-hidden="true" /></BaseButton>
          <BaseButton icon-only variant="ghost" :disabled="!!busyId" :aria-label="'Удалить вопрос: ' + item.question" title="Удалить" @click="askDelete(item)"><Trash2 :size="16" aria-hidden="true" /></BaseButton>
        </div>
      </article>
    </section>
    <BaseDialog v-model="editorOpen" :title="editingId ? 'Редактирование вопроса' : 'Новый вопрос'" size="wide" :close-disabled="editorBusy">
      <BaseField v-model="draft.question" label="Вопрос" :max-length="200" placeholder="Например, Как работает онлайн-открытка?" />
      <BaseField v-model="draft.answer" label="Ответ" multiline :max-length="4000" placeholder="Подробный ответ для посетителя сайта" />
      <BaseSwitch v-model="draft.active" label="Показывать на сайте" description="Выключенный вопрос не появляется в блоке «Частые вопросы»." :disabled="editorBusy" />
      <BaseNotice v-if="editorError" kind="error">{{ editorError }}</BaseNotice>
      <template #footer>
        <BaseButton variant="secondary" :disabled="editorBusy" @click="editorOpen = false">Отмена</BaseButton>
        <BaseButton :loading="editorBusy" :disabled="!draft.question.trim() || !draft.answer.trim()" @click="saveDraft">Сохранить</BaseButton>
      </template>
    </BaseDialog>
    <BaseDialog v-model="deleteOpen" title="Удаление вопроса" :close-disabled="deleteBusy">
      <p>Удалить вопрос «{{ deleteTarget?.question }}» без возможности восстановления?</p>
      <template #footer>
        <BaseButton :loading="deleteBusy" @click="removeItem">Подтвердить</BaseButton>
        <BaseButton variant="secondary" :disabled="deleteBusy" @click="deleteOpen = false">Отмена</BaseButton>
      </template>
    </BaseDialog>
  </main>
</template>

<style scoped>
.faq-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 4px; }
.faq-head h2 { margin: 0; }
.muted { color: var(--muted); font-size: .875rem; margin: 0; }
.faq-record { align-items: flex-start; }
.faq-copy { display: grid; gap: 4px; min-width: 0; }
.faq-copy small { color: var(--muted); overflow-wrap: anywhere; }
.faq-copy .faq-hidden { color: var(--brand-ink); font-weight: 650; }
.faq-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
</style>