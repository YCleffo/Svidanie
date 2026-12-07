<script setup lang="ts">
import { MessageCircle, Paperclip, Send, Plus, RefreshCw, X, ArrowLeft, Download, Search } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import type { AccountView, AdminPage } from '#shared/types/admin'
import type { SupportTicket, SupportThread, SupportStatus, SupportCategory } from '#shared/types/support'

const props = withDefaults(defineProps<{ operator?: boolean }>(), { operator: false })
const api = computed(() => '/api/' + (props.operator ? 'admin/' : '') + 'support/tickets')
const account = useState<AccountView | null>('admin-account', () => null)
const tickets = ref<SupportTicket[]>([])
const thread = ref<SupportThread | null>(null)
const creating = ref(false)
const loaded = ref(false)
const authRequired = ref(false)
const busy = ref(false)
const refreshing = ref(false)
const error = ref('')
const notice = ref('')
const subject = ref('')
const category = ref<SupportCategory>('general')
const body = ref('')
const attachments = ref<File[]>([])
const fileInput = useTemplateRef<HTMLInputElement>('fileInput')
const messagesBox = useTemplateRef<HTMLElement>('messagesBox')
const filterStatus = ref<SupportStatus | ''>('')
const filterCategory = ref<SupportCategory | ''>('')
const filterAssignment = ref('all')
const search = ref('')
const appliedSearch = ref('')
const offset = ref(0)
const pageSize = ref(15)
const total = ref(0)
const closeConfirm = ref(false)
const visibleTickets = computed(() => props.operator ? tickets.value : tickets.value.slice(offset.value, offset.value + pageSize.value))
const telegram = useTelegram()
const statuses: Record<SupportStatus, string> = { waiting_operator: 'Ожидает оператора', waiting_user: 'Ожидает пользователя', closed: 'Закрыто' }
const categories: Record<SupportCategory, string> = { general: 'Общий вопрос', payment: 'Оплата', technical: 'Техническая проблема', privacy: 'Конфиденциальность' }
const maxBytes = 5 * 1024 * 1024
const allowed = ['image/jpeg', 'image/png', 'image/webp', 'application/pdf', 'text/plain']
let requestId = ''
let timer: ReturnType<typeof setInterval> | undefined
let generation = 0
let disposed = false

function uuid() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6]! & 15) | 64
  bytes[8] = (bytes[8]! & 63) | 128
  const hex = [...bytes].map(value => value.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}
function resetComposer() {
  body.value = ''; attachments.value = []; requestId = ''
  if (fileInput.value) fileInput.value.value = ''
}
const composerDirty = computed(() => !!body.value.trim() || attachments.value.length > 0 || (creating.value && (!!subject.value.trim() || category.value !== 'general')))
const canDiscard = useUnsavedChanges(() => composerDirty.value, 'Отменить несохранённое сообщение?')
function describeError(caught: unknown) {
  const status = (caught as { statusCode?: number, status?: number })?.statusCode ?? (caught as { status?: number })?.status
  if (status === 401) { authRequired.value = true; tickets.value = []; total.value = 0; offset.value = 0; thread.value = null; resetComposer(); return 'Войдите в аккаунт.' }
  if (status === 404) return 'Обращение или вложение недоступно.'
  if (status === 409) return 'Действие недоступно: обращение закрыто, изменилось или достигнут лимит.'
  if (status === 413) return 'Размер вложений превышает 5 МБ.'
  if (status === 422) return 'Проверьте текст сообщения и формат вложений.'
  if (status === 429) return 'Слишком много запросов. Повторите немного позже.'
  return 'Не удалось выполнить действие. Повторите попытку.'
}
function date(value: string) { return new Date(value).toLocaleString('ru-RU', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) }
function size(bytes: number) { return bytes >= 1024 * 1024 ? (bytes / (1024 * 1024)).toFixed(1) + ' МБ' : Math.max(1, Math.ceil(bytes / 1024)) + ' КБ' }
function listQuery() {
  return { status: filterStatus.value || undefined, category: filterCategory.value || undefined, assigned: filterAssignment.value, search: appliedSearch.value, limit: pageSize.value, offset: offset.value, include_total: true }
}
async function loadList() {
  const current = generation
  if (props.operator) {
    let result = await $fetch<AdminPage<SupportTicket>>(api.value, { query: listQuery() })
    if (disposed || generation !== current) return
    if (offset.value > 0 && offset.value >= result.total) {
      offset.value = Math.max(0, Math.floor((result.total - 1) / pageSize.value) * pageSize.value)
      if (result.total) result = await $fetch<AdminPage<SupportTicket>>(api.value, { query: listQuery() })
      if (disposed || generation !== current) return
    }
    tickets.value = result.items; total.value = result.total
  } else {
    const result = await $fetch<SupportTicket[]>(api.value)
    if (disposed || generation !== current) return
    tickets.value = result; total.value = result.length
    if (offset.value >= result.length) offset.value = 0
  }
  authRequired.value = false; loaded.value = true
}
function replaceTicket(ticket: SupportTicket) {
  const old = tickets.value.findIndex(item => item.id === ticket.id)
  if (old >= 0) tickets.value.splice(old, 1, ticket)
  else if (!props.operator) tickets.value.unshift(ticket)
}
async function scrollBottom() {
  await nextTick()
  if (messagesBox.value) messagesBox.value.scrollTop = messagesBox.value.scrollHeight
}
async function openTicket(id: string) {
  if (busy.value || !canDiscard()) return
  const current = ++generation
  busy.value = true; error.value = ''; notice.value = ''
  try {
    const data = await $fetch<SupportThread>(api.value + '/' + id)
    if (disposed || generation !== current) return
    thread.value = data; creating.value = false; subject.value = ''; resetComposer()
    replaceTicket(data.ticket)
    await scrollBottom()
  } catch (caught) { error.value = describeError(caught) }
  finally { busy.value = false }
}
function createNew() {
  if (busy.value || !canDiscard()) return
  generation++; thread.value = null; creating.value = true; subject.value = ''; category.value = 'general'; resetComposer(); error.value = ''; notice.value = ''
}
function back() {
  if (busy.value || !canDiscard()) return
  generation++; thread.value = null; creating.value = false; subject.value = ''; resetComposer(); notice.value = ''
}
function addFiles(event: Event) {
  const input = event.target as HTMLInputElement
  const added = Array.from(input.files ?? [])
  input.value = ''
  const combined = [...attachments.value, ...added]
  if (combined.length > 3 || combined.reduce((total, file) => total + file.size, 0) > maxBytes) { error.value = 'До трёх файлов, общим размером не более 5 МБ.'; return }
  if (added.some(file => !allowed.includes(file.type) || !file.size || file.name.length > 180)) { error.value = 'Поддерживаются JPG, PNG, WebP, PDF и TXT.'; return }
  attachments.value = combined; error.value = ''; requestId = ''
}
function removeFile(index: number) { attachments.value.splice(index, 1); requestId = '' }
function encode(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = reject
    reader.onload = () => resolve(String(reader.result).split(',', 2)[1] ?? '')
    reader.readAsDataURL(file)
  })
}
const canSend = computed(() => !busy.value && (!!body.value.trim() || !!attachments.value.length) && (!creating.value || !!subject.value.trim()) && (creating.value || thread.value?.ticket.status !== 'closed'))
async function send() {
  if (!canSend.value || (!creating.value && !thread.value)) return
  busy.value = true; error.value = ''; notice.value = ''; generation++
  try {
    requestId ||= uuid()
    const files = await Promise.all(attachments.value.map(async file => ({ name: file.name, mime: file.type, data: await encode(file) })))
    const payload = { request_id: requestId, body: body.value, attachments: files }
    const result = await $fetch<SupportThread>(creating.value ? api.value : api.value + '/' + thread.value!.ticket.id + '/messages', {
      method: 'POST', body: creating.value ? { ...payload, subject: subject.value, category: category.value } : payload,
    })
    thread.value = result; creating.value = false; subject.value = ''; resetComposer(); replaceTicket(result.ticket)
    notice.value = 'Сообщение отправлено.'
    await scrollBottom()
    await loadList()
  } catch (caught) { error.value = describeError(caught) }
  finally { busy.value = false }
}
async function updateTicket(action: 'status' | 'assignment', value: SupportStatus | boolean, confirmed = false) {
  if (!thread.value || busy.value) return
  if (action === 'status' && value === 'closed' && !confirmed) { closeConfirm.value = true; return }
  closeConfirm.value = false
  busy.value = true; generation++; error.value = ''; notice.value = ''
  try {
    const result = await $fetch<SupportThread>(api.value + '/' + thread.value.ticket.id + '/' + action, {
      method: 'PUT', body: action === 'status' ? { status: value } : { assigned: value },
    })
    thread.value = result; replaceTicket(result.ticket)
    await loadList()
  } catch (caught) { error.value = describeError(caught) }
  finally { busy.value = false }
}
async function refresh(silent = false) {
  if (busy.value || refreshing.value || disposed || authRequired.value && silent) return
  refreshing.value = true
  const current = generation
  try {
    await loadList()
    const id = thread.value?.ticket.id
    if (id && !busy.value && current === generation) {
      const result = await $fetch<SupportThread>(api.value + '/' + id)
      if (disposed || busy.value || current !== generation || thread.value?.ticket.id !== id) return
      const changed = result.messages.length !== thread.value.messages.length
      const box = messagesBox.value
      const atBottom = !box || box.scrollHeight - box.clientHeight - box.scrollTop < 80
      thread.value = result
      if (changed && atBottom) await scrollBottom()
    }
    if (!silent) error.value = ''
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    if (!silent || status === 401) error.value = describeError(caught)
  } finally { refreshing.value = false; loaded.value = true }
}
function applyFilters() { offset.value = 0; void refresh() }
function submitSearch() {
  if (refreshing.value || busy.value) return
  appliedSearch.value = search.value.trim()
  applyFilters()
}
function changePage(value: { offset: number, limit: number }) {
  offset.value = value.offset; pageSize.value = value.limit
  if (props.operator) void refresh()
}
onMounted(async () => {
  if (!props.operator && telegram.active.value && telegram.status.value !== 'authenticated') {
    authRequired.value = true; loaded.value = true
  } else await refresh()
  if (!disposed) timer = setInterval(() => { if (!document.hidden) void refresh(true) }, 15000)
})
defineExpose({ refresh, busy: computed(() => busy.value || refreshing.value) })
onBeforeUnmount(() => { disposed = true; if (timer) clearInterval(timer) })
</script>

<template>
  <div class="support-desk">
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <BaseButton v-if="error && !tickets.length" variant="secondary" :disabled="refreshing || busy" @click="refresh()">Повторить загрузку</BaseButton>
    <BaseNotice v-if="notice" kind="success">{{ notice }}</BaseNotice>
    <p v-if="!loaded && !error" role="status">Загрузка обращений…</p>
    <section v-else-if="authRequired" class="editor-panel editor-content">
      <h2>Войдите для обращения в поддержку</h2>
      <p>Ваши сообщения и вложения будут доступны только вам и службе поддержки.</p>
      <NuxtLink v-if="!operator" to="/account" class="ui-button ui-button--primary">Войти через Telegram</NuxtLink>
      <NuxtLink v-else to="/admin/login" class="ui-button ui-button--primary">Войти в админку</NuxtLink>
    </section>
    <template v-else-if="loaded">
      <div v-if="operator" class="editor-panel support-filters">
        <label class="field">Статус<select v-model="filterStatus" class="ui-input" :disabled="refreshing || busy" @change="applyFilters"><option value="">Все</option><option v-for="(label, key) in statuses" :key="key" :value="key">{{ label }}</option></select></label>
        <label class="field">Категория<select v-model="filterCategory" class="ui-input" :disabled="refreshing || busy" @change="applyFilters"><option value="">Все</option><option v-for="(label, key) in categories" :key="key" :value="key">{{ label }}</option></select></label>
        <label class="field">Назначение<select v-model="filterAssignment" class="ui-input" :disabled="refreshing || busy" @change="applyFilters"><option value="all">Все</option><option value="mine">Мои</option><option value="unassigned">Без оператора</option></select></label>
        <form class="support-search admin-search-form" @submit.prevent="submitSearch"><label class="field">Поиск по теме<input v-model="search" class="ui-input" maxlength="100" placeholder="Тема обращения"></label><BaseButton icon-only type="submit" :disabled="refreshing || busy" aria-label="Найти" title="Найти"><Search :size="19" aria-hidden="true" /></BaseButton></form>
      </div>
      <div class="support-workspace" :class="{ 'support-active': thread || creating }">
        <aside class="editor-panel support-list">
          <div class="support-heading"><h2>{{ operator ? 'Очередь' : 'Мои обращения' }}</h2><BaseButton v-if="!operator" icon-only variant="ghost" aria-label="Обновить обращения" title="Обновить обращения" :disabled="busy || refreshing" @click="refresh()"><RefreshCw :size="18" aria-hidden="true" /></BaseButton></div>
          <BaseButton v-if="!operator" :disabled="busy" @click="createNew"><Plus :size="18" aria-hidden="true" /> Новое обращение</BaseButton>
          <p v-if="!tickets.length && !error && !refreshing" class="support-muted">Обращений пока нет.</p>
          <button v-for="ticket in visibleTickets" :key="ticket.id" type="button" class="support-ticket" :aria-pressed="thread?.ticket.id === ticket.id" :disabled="busy" @click="openTicket(ticket.id)">
            <strong>{{ ticket.subject }}</strong>
            <small v-if="operator">{{ ticket.creator_name }} · {{ categories[ticket.category] }}</small>
            <small>{{ date(ticket.updated_at) }}</small>
            <span class="support-status" :data-status="ticket.status">{{ statuses[ticket.status] }}</span>
          </button>
          <BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="refreshing || busy" label="Страницы обращений" @change="changePage" />
        </aside>
        <section class="editor-panel support-conversation">
          <template v-if="thread || creating">
            <div class="support-heading"><BaseButton icon-only variant="ghost" class="support-back" aria-label="К списку обращений" title="К списку обращений" :disabled="busy" @click="back"><ArrowLeft :size="20" aria-hidden="true" /></BaseButton><div class="support-thread-title"><h2>{{ creating ? 'Новое обращение' : thread?.ticket.subject }}</h2><small v-if="thread">{{ categories[thread.ticket.category] }} · {{ statuses[thread.ticket.status] }}</small><small v-if="operator && thread">{{ thread.ticket.creator_name }} · {{ thread.ticket.id }}</small></div></div>
            <div v-if="thread" class="support-actions support-thread-actions ui-action-group">
              <template v-if="operator">
                <BaseButton v-if="!thread.ticket.assigned_to" variant="secondary" :disabled="busy" @click="updateTicket('assignment', true)">Взять в работу</BaseButton>
                <BaseButton v-else-if="thread.ticket.assigned_to === account?.id" variant="secondary" :disabled="busy" @click="updateTicket('assignment', false)">Снять назначение</BaseButton>
                <span v-else class="support-muted">Назначено другому оператору</span>
                <BaseButton v-if="thread.ticket.status === 'waiting_operator'" variant="secondary" :disabled="busy" @click="updateTicket('status', 'waiting_user')">Ожидать пользователя</BaseButton>
                <BaseButton v-if="thread.ticket.status === 'waiting_user'" variant="secondary" :disabled="busy" @click="updateTicket('status', 'waiting_operator')">Вернуть в очередь</BaseButton>
              </template>
              <BaseButton v-if="thread.ticket.status === 'closed'" variant="secondary" :disabled="busy" @click="updateTicket('status', 'waiting_operator')">Возобновить</BaseButton>
              <BaseButton v-else variant="secondary" :disabled="busy" @click="updateTicket('status', 'closed')">Закрыть</BaseButton>
            </div>
            <div v-if="thread" ref="messagesBox" class="support-messages" role="log" aria-label="Переписка">
              <article v-for="message in thread.messages" :key="message.id" class="support-message" :class="{ 'support-own': message.sender === (operator ? 'operator' : 'user') }">
                <div class="support-message-meta"><strong>{{ message.sender === 'operator' ? 'Поддержка' : 'Пользователь' }}</strong><time :datetime="message.created_at">{{ date(message.created_at) }}</time></div>
                <p v-if="message.body">{{ message.body }}</p>
                <a v-for="file in message.attachments" :key="file.id" class="support-attachment" :href="api + '/' + thread.ticket.id + '/attachments/' + file.id" download><Download :size="18" aria-hidden="true" /><span>{{ file.name }}<small>{{ size(file.size) }}</small></span></a>
              </article>
            </div>
            <form v-if="creating || thread?.ticket.status !== 'closed'" class="support-compose" @submit.prevent="send">
              <template v-if="creating"><label class="field">Тема<input v-model="subject" class="ui-input" maxlength="160" required :disabled="busy" placeholder="Кратко опишите вопрос" @input="requestId = ''"></label><label class="field">Категория<select v-model="category" class="ui-input" :disabled="busy" @change="requestId = ''"><option v-for="(label, key) in categories" :key="key" :value="key">{{ label }}</option></select></label></template>
              <label class="field">Сообщение<textarea v-model="body" class="ui-input" rows="4" maxlength="8000" placeholder="Опишите ваш вопрос…" :disabled="busy" @input="requestId = ''" /></label>
              <div v-if="attachments.length" class="support-files"><div v-for="(file, index) in attachments" :key="index"><Paperclip :size="15" aria-hidden="true" /><span>{{ file.name }} · {{ size(file.size) }}</span><BaseButton icon-only variant="ghost" :aria-label="'Удалить ' + file.name" :title="'Удалить ' + file.name" :disabled="busy" @click="removeFile(index)"><X :size="16" aria-hidden="true" /></BaseButton></div></div>
              <div class="support-actions ui-action-group"><input ref="fileInput" type="file" accept="image/jpeg,image/png,image/webp,application/pdf,text/plain,.pdf,.txt" multiple hidden :disabled="busy" @change="addFiles"><BaseButton variant="secondary" :disabled="busy || attachments.length >= 3" @click="fileInput?.click()"><Paperclip :size="17" aria-hidden="true" /> Прикрепить</BaseButton><BaseButton type="submit" :disabled="!canSend"><Send :size="17" aria-hidden="true" /> {{ busy ? 'Отправляем…' : 'Отправить' }}</BaseButton></div>
              <small class="support-muted">JPG, PNG, WebP, PDF, TXT · до 3 файлов, суммарно до 5 МБ. Не отправляйте пароли и банковские реквизиты.</small>
            </form>
            <p v-else class="support-muted">Обращение закрыто. Его можно возобновить.</p>
          </template>
          <div v-else class="support-empty"><MessageCircle :size="44" aria-hidden="true" /><h2>{{ operator ? 'Выберите обращение' : 'Чем можем помочь?' }}</h2><p>{{ operator ? 'Здесь появится переписка с пользователем.' : 'Создайте обращение, чтобы связаться с поддержкой.' }}</p><BaseButton v-if="!operator" @click="createNew">Создать обращение</BaseButton></div>
        </section>
      </div>
    </template>
    <BaseDialog v-model="closeConfirm" title="Закрыть обращение" :close-disabled="busy">
      <p>Обращение перейдёт в статус «Закрыто». При необходимости его можно будет возобновить.</p>
      <BaseButton :loading="busy" @click="updateTicket('status', 'closed', true)">Подтвердить</BaseButton>
      <BaseButton variant="secondary" :disabled="busy" @click="closeConfirm = false">Отмена</BaseButton>
    </BaseDialog>
  </div>
</template>

<style scoped>
.support-desk{display:grid;gap:14px;min-width:0}.support-filters{display:flex;flex-wrap:wrap;gap:12px;align-items:end}.support-filters .field{flex:1;min-width:145px}.support-search{display:flex;flex:2;align-items:end;gap:8px;min-width:240px}.support-workspace{display:grid;grid-template-columns:minmax(210px,290px) minmax(0,1fr);gap:14px;align-items:start}.support-list{display:grid;gap:8px;min-width:0;max-height:80dvh;overflow:auto}.support-heading{display:flex;align-items:center;gap:9px;justify-content:space-between}.support-heading h2{font-size:1.1rem;font-weight:750;overflow-wrap:anywhere}.support-icon{display:inline-grid;place-items:center;flex:none;width:36px;height:36px;border-radius:10px;cursor:pointer}.support-icon:hover{background:#a8295e12}.support-ticket{display:grid;gap:4px;text-align:left;padding:12px 10px;border:1px solid var(--line,#e6dce1);border-radius:12px;cursor:pointer;min-width:0}.support-ticket strong{font-size:.92rem;overflow-wrap:anywhere}.support-ticket small,.support-muted,.support-thread-title small{font-size:.78rem;color:var(--muted,#756570);overflow-wrap:anywhere}.support-ticket[aria-pressed=true]{border-color:#a8295e;background:#a8295e0b}.support-status{font-size:.72rem;font-weight:650;justify-self:start;color:#9b641f}.support-status[data-status=waiting_user]{color:#2c6c8c}.support-status[data-status=closed]{color:var(--muted,#756570)}.support-conversation{display:grid;gap:12px;min-width:0;min-height:430px}.support-thread-title{flex:1;min-width:0;display:grid;gap:4px}.support-back{display:none}.support-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.support-thread-actions{border-bottom:1px solid var(--line,#e6dce1);padding-bottom:10px}.support-messages{display:flex;flex-direction:column;gap:12px;max-height:52dvh;min-height:180px;overflow:auto;padding:6px;overscroll-behavior:contain}.support-message{align-self:flex-start;max-width:90%;min-width:100px;border-radius:15px 15px 15px 4px;background:var(--surface,#f6eff3);border:1px solid var(--line,#e6dce1);padding:11px 13px;overflow-wrap:anywhere}.support-own{align-self:flex-end;background:#a8295e0c;border-color:#a8295e28;border-radius:15px 15px 4px 15px}.support-message-meta{display:flex;align-items:center;justify-content:space-between;gap:12px;font-size:.72rem;color:var(--muted,#756570);margin-bottom:5px}.support-message p{white-space:pre-wrap;line-height:1.55}.support-attachment{display:flex;gap:8px;align-items:center;padding:8px;border:1px solid var(--line,#e6dce1);border-radius:9px;margin-top:8px;font-size:.84rem;min-width:0}.support-attachment span{min-width:0;overflow-wrap:anywhere}.support-attachment small{display:block;color:var(--muted,#756570)}.support-compose{display:grid;gap:10px}.support-compose textarea{resize:vertical}.support-files{display:grid;gap:5px}.support-files>div{display:flex;align-items:center;gap:6px;font-size:.78rem}.support-files span{flex:1;min-width:0;overflow-wrap:anywhere}.support-empty{display:grid;place-items:center;align-content:center;gap:12px;min-height:360px;text-align:center;color:var(--muted,#756570)}.support-empty h2{font-size:1.2rem;font-weight:700;color:var(--ink,#483640)}@media(max-width:740px){.support-workspace{grid-template-columns:1fr}.support-workspace:not(.support-active) .support-conversation{display:none}.support-active .support-list{display:none}.support-back{display:inline-grid}.support-list{max-height:none}.support-messages{max-height:45dvh}.support-filters{padding:10px}.support-conversation{min-height:0}.support-message{max-width:94%}}
</style>
