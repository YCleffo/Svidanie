<script setup lang="ts">
import { Check, Copy, Plus, Trash2 } from '@lucide/vue'
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { BrandingView } from '#shared/types/branding'
import type { ExecutorView } from '#shared/types/executor'
import type { CustomVariableInput, LegalVariable } from '#shared/types/legal'
import { problemText } from '#shared/utils/errors'

definePageMeta({ layout: 'admin' })
useHead({ title: 'Переменные документов' })

const variables = ref<LegalVariable[]>([])
const loading = ref(false)
const error = ref('')
const busyToken = ref('')
const copied = ref('')
const executor = ref<ExecutorView | null>(null)
const branding = ref<BrandingView | null>(null)
const saveBusy = ref('')
const drafts = reactive<Record<string, string>>({})
let copyTimer: ReturnType<typeof setTimeout> | undefined

const custom = computed(() => variables.value.filter(item => item.custom))
const builtinGroups = computed(() => {
  const groups = new Map<string, LegalVariable[]>()
  for (const item of variables.value) {
    if (item.custom) continue
    groups.set(item.category, [...(groups.get(item.category) ?? []), item])
  }
  return [...groups.entries()]
})

async function load() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    variables.value = await $fetch<LegalVariable[]>('/api/admin/legal-variables')
    syncDrafts()
  } catch {
    error.value = 'Не удалось получить переменные. Попробуйте ещё раз.'
  } finally {
    loading.value = false
  }
}
function editable(item: LegalVariable) {
  return !item.custom && item.source !== 'tariffs'
}
function syncDrafts() {
  for (const item of variables.value) {
    if (editable(item)) drafts[item.id] = item.value ?? ''
  }
}
async function loadSources() {
  const [exec, brand] = await Promise.allSettled([
    $fetch<ExecutorView>('/api/admin/executor'),
    $fetch<BrandingView>('/api/admin/branding'),
  ])
  executor.value = exec.status === 'fulfilled' ? exec.value : null
  branding.value = brand.status === 'fulfilled' ? brand.value : null
}
onMounted(() => {
  void load()
  void loadSources()
})
onBeforeUnmount(() => clearTimeout(copyTimer))

async function copy(token: string) {
  try {
    await navigator.clipboard.writeText('[[' + token + ']]')
    copied.value = token
    clearTimeout(copyTimer)
    copyTimer = setTimeout(() => { copied.value = '' }, 1500)
  } catch {
    error.value = 'Буфер обмена недоступен. Скопируйте токен вручную.'
  }
}

const creating = ref(false)
const createOpen = ref(false)
const createError = ref('')
const newVariable = ref<CustomVariableInput>({ token: '', value: '' })

function tokenProblem(token: string) {
  if (!/^[a-z][a-z0-9_]{1,31}$/.test(token)) return 'Токен: латиница в нижнем регистре, цифры и _, от 2 до 32 символов, начинается с буквы.'
  if (variables.value.some(item => item.id === token)) return 'Такой токен уже занят.'
  return ''
}
function valueProblem(value: string) {
  if (!value.trim()) return 'Значение не может быть пустым.'
  if (value.includes('<') || value.includes('>')) return 'Значение — обычный текст без угловых скобок.'
  return ''
}

async function createVariable() {
  if (creating.value) return
  const problem = tokenProblem(newVariable.value.token) || valueProblem(newVariable.value.value)
  if (problem) { createError.value = problem; return }
  creating.value = true
  createError.value = ''
  try {
    const created = await $fetch<LegalVariable>('/api/admin/legal-variables', {
      method: 'POST',
      body: { token: newVariable.value.token, value: newVariable.value.value.trim() },
    })
    variables.value = [...variables.value, created].sort((a, b) => a.id.localeCompare(b.id))
    newVariable.value = { token: '', value: '' }
    createOpen.value = false
  } catch (caught) {
    const code = (caught as { statusCode?: number }).statusCode
    createError.value = code === 409 ? 'Такой токен уже существует.' : code === 422 ? 'Токен занят встроенной переменной.' : 'Не удалось сохранить переменную.'
  } finally {
    creating.value = false
  }
}

async function saveVariable(item: LegalVariable, value: string) {
  if (busyToken.value) return
  const problem = valueProblem(value)
  if (problem) { error.value = problem; return }
  busyToken.value = item.id
  error.value = ''
  try {
    const updated = await $fetch<LegalVariable>('/api/admin/legal-variables/' + item.id, {
      method: 'PUT',
      body: { value: value.trim() },
    })
    variables.value = variables.value.map(row => (row.id === updated.id ? updated : row))
  } catch {
    error.value = 'Не удалось сохранить значение. Попробуйте ещё раз.'
  } finally {
    busyToken.value = ''
  }
}

async function removeVariable(item: LegalVariable) {
  if (busyToken.value) return
  busyToken.value = item.id
  error.value = ''
  try {
    await $fetch(`/api/admin/legal-variables/${item.id}`, { method: 'DELETE' })
    variables.value = variables.value.filter(row => row.id !== item.id)
  } catch {
    error.value = 'Не удалось удалить переменную. Попробуйте ещё раз.'
  } finally {
    busyToken.value = ''
  }
}

async function saveBuiltin(item: LegalVariable) {
  if (saveBusy.value) return
  const value = drafts[item.id] ?? ''
  saveBusy.value = item.id
  error.value = ''
  try {
    if (item.source === 'executor') {
      const current = executor.value
      if (!current) { error.value = 'Реквизиты не загружены. Обновите страницу.'; return }
      let next = value.trim()
      if (item.id === 'legal_type') {
        const entry = Object.entries(current.legal_types).find(([, label]) => label === next)
        if (!entry) { error.value = 'Выберите форму из списка.'; return }
        next = entry[0]
      }
      const fields = {
        legal_name: current.legal_name,
        legal_short_name: current.legal_short_name,
        legal_type: current.legal_type,
        inn: current.inn,
        ogrn: current.ogrn,
        kpp: current.kpp,
        legal_address: current.legal_address,
        postal_address: current.postal_address,
        email: current.email,
        phone: current.phone,
        support: current.support,
        support_telegram: current.support_telegram,
        website: current.website,
        tax_regime: current.tax_regime,
      }
      executor.value = await $fetch<ExecutorView>('/api/admin/executor', {
        method: 'PUT',
        body: { ...fields, [item.id]: next === '' ? null : next, revision: current.revision },
      })
    } else if (item.source === 'branding') {
      const current = branding.value
      if (!current) { error.value = 'Брендинг не загружен. Обновите страницу.'; return }
      branding.value = await $fetch<BrandingView>('/api/admin/branding', {
        method: 'PUT',
        body: { ...current, name: value, revision: current.revision },
      })
    }
    await Promise.all([load(), loadSources()])
  } catch (caught) {
    const result = caught as { statusCode?: number, data?: { detail?: unknown } }
    error.value = result.statusCode === 409
      ? 'Значения изменились в другом месте. Обновите страницу и повторите.'
      : problemText(result.data?.detail) || 'Не удалось сохранить значение.'
  } finally {
    saveBusy.value = ''
  }
}

function valueText(item: LegalVariable) {
  return item.value ?? (item.required ? 'Нужно заполнить' : item.absent)
}
</script>

<template>
  <div class="admin-page">
    <AdminPageHeader
      title="Переменные документов"
      description="Встроенные значения берутся из настроек сервиса и тарифов. Свои переменные добавляйте сюда и вставляйте в текст документов как [[токен]]."
      :refresh="load"
      :refreshing="loading"
      refresh-label="Обновить переменные"
    >
      <template #actions>
        <NuxtLink class="back-link" to="/admin/legal">К документам</NuxtLink>
      </template>
    </AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseNotice kind="info">
      Цена публикации и дополнительные услуги обновляются в документах при перепубликации редакции;
      кнопка «Обновить все документы» на странице документов делает это для всех четырёх документов сразу.
    </BaseNotice>
    <section class="editor-panel editor-content">
      <div class="variables-head">
        <h2>Свои переменные</h2>
        <BaseButton @click="createOpen = true"><Plus :size="17" aria-hidden="true" />Добавить переменную</BaseButton>
      </div>
      <p v-if="!custom.length" class="muted">Своих переменных пока нет.</p>
      <div v-for="item in custom" :key="item.id" class="variable-row">
        <div class="variable-meta">
          <code>[[{{ item.id }}]]</code>
          <BaseButton icon-only variant="secondary" :aria-label="'Скопировать токен ' + item.id" title="Скопировать токен" @click="copy(item.id)">
            <Check v-if="copied === item.id" :size="16" aria-hidden="true" /><Copy v-else :size="16" aria-hidden="true" />
          </BaseButton>
        </div>
        <BaseField :model-value="item.value ?? ''" :label="'Значение переменной ' + item.id" :max-length="2000" placeholder="Например, скидка по промокоду" @update:model-value="item.value = $event" />
        <div class="variable-actions">
          <BaseButton :loading="busyToken === item.id" @click="saveVariable(item, item.value ?? '')">Сохранить</BaseButton>
          <BaseButton icon-only variant="secondary" :disabled="busyToken === item.id" :aria-label="'Удалить переменную ' + item.id" title="Удалить переменную" @click="removeVariable(item)">
            <Trash2 :size="16" aria-hidden="true" />
          </BaseButton>
        </div>
      </div>
    </section>
    <section class="editor-panel editor-content">
      <h2>Встроенные переменные</h2>
      <p class="muted">Реквизиты и название сервиса можно править здесь: значение сохраняется в реквизитах или брендинге и подставится в документы при публикации. Цены редактируются в разделе «Платежи».</p>
      <div v-for="[category, items] in builtinGroups" :key="category" class="variable-group">
        <h3>{{ category }}</h3>
        <div v-for="item in items" :key="item.id" class="variable-static">
          <div class="variable-meta">
            <strong>{{ item.label }}</strong>
            <code>[[{{ item.id }}]]</code>
            <BaseButton icon-only variant="secondary" :aria-label="'Скопировать токен ' + item.id" title="Скопировать токен" @click="copy(item.id)">
              <Check v-if="copied === item.id" :size="16" aria-hidden="true" /><Copy v-else :size="16" aria-hidden="true" />
            </BaseButton>
          </div>
          <div v-if="item.source === 'tariffs'" class="variable-edit">
            <p :class="item.required && !item.value ? 'missing' : 'muted'">{{ valueText(item) }}</p>
            <BaseButton variant="secondary" @click="navigateTo('/admin/payments')">Править в «Платежах»</BaseButton>
          </div>
          <div v-else-if="editable(item)" class="variable-edit">
            <select v-if="item.id === 'legal_type' && executor" v-model="drafts[item.id]" class="ui-input" :aria-label="'Значение: ' + item.label">
              <option v-for="(label, key) in executor.legal_types" :key="key" :value="label">{{ label }}</option>
            </select>
            <BaseField v-else :model-value="drafts[item.id] ?? ''" :label="'Значение: ' + item.label" :max-length="600" @update:model-value="drafts[item.id] = $event" />
            <BaseButton :loading="saveBusy === item.id" @click="saveBuiltin(item)">Сохранить</BaseButton>
          </div>
          <p v-else :class="item.required && !item.value ? 'missing' : 'muted'">{{ valueText(item) }}</p>
        </div>
      </div>
    </section>
    <BaseDialog v-model="createOpen" title="Своя переменная" size="wide">
      <p class="muted">Токен вставляйте в текст документа как [[токен]]. Значение — обычный текст без угловых скобок.</p>
      <BaseField v-model="newVariable.token" label="Токен переменной" placeholder="например promo_discount" />
      <BaseField v-model="newVariable.value" label="Значение" :max-length="2000" placeholder="Например, 10 процентов скидки" />
      <BaseNotice v-if="createError" kind="error">{{ createError }}</BaseNotice>
      <template #footer>
        <BaseButton variant="secondary" @click="createOpen = false">Отмена</BaseButton>
        <BaseButton :loading="creating" @click="createVariable">Сохранить переменную</BaseButton>
      </template>
    </BaseDialog>
  </div>
</template>

<style scoped>
.variables-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.variables-head h2, .editor-panel h2 { margin: 0; }
.editor-panel h2 { margin-bottom: 8px; }
.muted { color: var(--muted); font-size: .875rem; margin: 0 0 12px; }
.missing { color: var(--brand-ink); font-size: .875rem; margin: 0 0 12px; }
.variable-row { display: grid; gap: 10px; padding: 12px 0; border-bottom: 1px solid var(--line); }
.variable-row:last-child { border-bottom: 0; }
.variable-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.variable-meta code { background: var(--surface); border-radius: var(--ui-control-radius); padding: 2px 8px; font-size: .8125rem; }
.variable-actions { display: flex; gap: 8px; }
.variable-group h3 { margin: 14px 0 6px; font-size: .9375rem; }
.variable-static { padding: 10px 0; border-bottom: 1px solid var(--line); }
.variable-static:last-child { border-bottom: 0; }
.variable-static p { margin: 4px 0 0; overflow-wrap: anywhere; }
.variable-edit { display: flex; align-items: flex-end; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
.variable-edit .field { flex: 1 1 240px; margin: 0; }
.variable-edit select.ui-input { flex: 1 1 240px; }
</style>