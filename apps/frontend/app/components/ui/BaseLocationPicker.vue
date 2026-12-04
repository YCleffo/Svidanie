<script setup lang="ts">
import { MapPin, X, Check } from '@lucide/vue'
import type { MeetingLocation } from '#shared/types/invitations'
import { addressResults } from '#shared/utils/meeting-location'

const props = withDefaults(defineProps<{ label?: string, placeholder?: string, suggestions?: string[], required?: boolean, modelValue?: string, location?: MeetingLocation | null, hideLabel?: boolean }>(), {
  label: 'Место', placeholder: 'Где встретимся?', required: false, suggestions: () => [], modelValue: '', location: null,
})
const emit = defineEmits<{ 'update:modelValue': [value: string], 'update:location': [value: MeetingLocation | null] }>()
const id = useId()
const root = useTemplateRef<HTMLElement>('root')
const input = useTemplateRef<HTMLInputElement>('input')
const trigger = useTemplateRef<HTMLButtonElement>('trigger')
const expanded = ref(false)
const mapComponent = shallowRef<typeof import('./LocationMap.client.vue').default>()
const mapLoadState = ref<'idle' | 'loading' | 'error'>('idle')
async function loadMap() {
  if (mapComponent.value || mapLoadState.value === 'loading') return
  mapLoadState.value = 'loading'
  try {
    mapComponent.value = (await import('./LocationMap.client.vue')).default
    mapLoadState.value = 'idle'
  } catch {
    mapLoadState.value = 'error'
  }
}
const text = computed({ get: () => props.modelValue ?? '', set: value => emit('update:modelValue', value) })
watchEffect(() => {
  input.value?.setCustomValidity(props.required && !props.location && !text.value.trim() ? 'Укажите место встречи или выберите точку на карте.' : '')
}, { flush: 'post' })
const apiKey = useRuntimeConfig().public.geoapifyKey
const draft = ref<MeetingLocation | null>(null)
const draftLabel = ref<string | null>(null)
const reverseState = ref<'idle' | 'loading' | 'empty' | 'error'>('idle')
let reverseRequest: AbortController | undefined
let reverseDelay: ReturnType<typeof setTimeout> | undefined
function cancelReverse() { if (reverseDelay) clearTimeout(reverseDelay); reverseRequest?.abort() }
const searchEnabled = ref(false)
const results = ref<MeetingLocation[]>([])
const searchState = ref<'idle' | 'loading' | 'empty' | 'error'>('idle')
let debounce: ReturnType<typeof setTimeout> | undefined
let controller: AbortController | undefined
function cancelSearch() {
  if (debounce) clearTimeout(debounce)
  controller?.abort()
  controller = undefined
}
function canAutofill() {
  return !text.value.trim() || (!!props.location?.address && text.value === props.location.address.slice(0, 120))
}
function selectPoint(value: MeetingLocation) {
  cancelReverse()
  reverseState.value = 'idle'
  draft.value = value
  draftLabel.value = canAutofill() ? '' : null
  if (value.address) {
    if (canAutofill()) draftLabel.value = value.address.slice(0, 120)
    return
  }
  reverseState.value = 'loading'
  reverseDelay = setTimeout(() => { void reverse() }, 450)
}
function chooseAddress(value: MeetingLocation) {
  cancelSearch()
  searchEnabled.value = false
  results.value = []
  searchState.value = 'idle'
  selectPoint(value)
  draftLabel.value = value.address.slice(0, 120)
}
function search() {
  cancelSearch()
  results.value = []
  searchState.value = 'idle'
  const query = text.value.trim()
  if (!apiKey || !searchEnabled.value || !expanded.value || query.length < 3) return
  searchState.value = 'loading'
  debounce = setTimeout(async () => {
    const request = new AbortController()
    controller = request
    try {
      const params = new URLSearchParams({ text: query, lang: 'ru', limit: '5', format: 'json', apiKey })
      const response = await fetch('https://api.geoapify.com/v1/geocode/autocomplete?' + params, { signal: request.signal, referrerPolicy: 'origin' })
      if (!response.ok) throw new Error('Address search failed')
      const value: unknown = await response.json()
      if (request.signal.aborted) return
      results.value = addressResults(value)
      searchState.value = results.value.length ? 'idle' : 'empty'
    } catch { if (!request.signal.aborted) searchState.value = 'error' }
  }, 450)
}
watch([text, searchEnabled], search)
watch(text, () => { if (expanded.value) draftLabel.value = null })
async function reverse() {
  if (reverseDelay) clearTimeout(reverseDelay)
  reverseDelay = undefined
  const position = draft.value
  if (!position || !expanded.value) return
  reverseRequest?.abort()
  const request = new AbortController()
  reverseRequest = request
  reverseState.value = 'loading'
  const timeout = setTimeout(() => { if (reverseRequest === request && !request.signal.aborted) { reverseState.value = 'error'; request.abort() } }, 8000)
  try {
    let address = ''
    if (apiKey) {
      const params = new URLSearchParams({ lat: String(position.latitude), lon: String(position.longitude), lang: 'ru', format: 'json', apiKey })
      const response = await fetch('https://api.geoapify.com/v1/geocode/reverse?' + params, { signal: request.signal, referrerPolicy: 'origin' })
      if (!response.ok) throw new Error('Reverse lookup failed')
      const value: unknown = await response.json()
      address = addressResults(value)[0]?.address ?? ''
    } else {
      const response = await fetch('/internal/location-reverse', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ latitude: position.latitude, longitude: position.longitude }),
        signal: request.signal, referrerPolicy: 'no-referrer',
      })
      if (!response.ok) throw new Error('Reverse lookup failed')
      const value: unknown = await response.json()
      if (value && typeof value === 'object' && 'address' in value && typeof value.address === 'string') address = value.address.slice(0, 300)
    }
    if (request.signal.aborted || draft.value !== position || !expanded.value) return
    if (!address) { reverseState.value = 'empty'; return }
    draft.value = { ...position, address, source: apiKey ? 'geoapify' : 'manual' }
    if (canAutofill()) draftLabel.value = address.slice(0, 120)
    reverseState.value = 'idle'
  } catch { if (!request.signal.aborted) reverseState.value = 'error' } finally { clearTimeout(timeout) }
}
function open() {
  draft.value = props.location ? { ...props.location } : null
  draftLabel.value = null
  expanded.value = true
  void loadMap()
  if (draft.value) {
    if (!draft.value.address) selectPoint(draft.value)
    else if (!text.value.trim()) draftLabel.value = draft.value.address.slice(0, 120)
  }
}
function confirm() {
  if (!draft.value || reverseState.value === 'loading') return
  const label = draftLabel.value || (!text.value.trim() ? draft.value.address.slice(0, 120) : null)
  emit('update:location', draft.value)
  if (label) text.value = label
  close(true)
}
function clearPoint() {
  emit('update:location', null)
  close(true)
}
function close(restore = false) {
  if (!expanded.value) return
  expanded.value = false
  draft.value = null
  draftLabel.value = null
  searchEnabled.value = false
  cancelSearch()
  results.value = []
  searchState.value = 'idle'
  cancelReverse()
  reverseState.value = 'idle'
  if (restore) trigger.value?.focus({ preventScroll: true })
}
function outside(event: Event) {
  if (root.value && !event.composedPath().includes(root.value)) close()
}
function escape(event: KeyboardEvent) {
  if (!expanded.value) return
  event.stopPropagation()
  event.preventDefault()
  close(true)
}
onMounted(() => { document.addEventListener('click', outside) })
onBeforeUnmount(() => { cancelSearch(); cancelReverse(); document.removeEventListener('click', outside) })
</script>

<template>
  <div ref="root" class="location-field" @keydown.esc="escape">
    <label :for="id" class="field-label" :class="{ 'sr-only': hideLabel }">{{ label }}</label>
    <div class="location-input-wrap">
      <input :id="id" ref="input" v-model="text" :required="required && !location" :aria-required="required" class="ui-input location-input" type="text" :placeholder="placeholder" maxlength="120" autocomplete="off">
      <button v-if="text" type="button" class="location-icon location-clear" aria-label="Очистить место" @click="text = ''"><X :size="17" aria-hidden="true" /></button>
      <button ref="trigger" type="button" class="location-icon location-trigger" aria-label="Открыть карту" :aria-expanded="expanded" :aria-controls="id + '-maps'" @click="expanded ? close() : open()"><MapPin :size="21" :stroke-width="1.8" aria-hidden="true" /></button>

    </div>
    <div v-if="suggestions.length" class="location-suggestions" role="group" aria-label="Предложенные места">
      <button v-for="suggestion in suggestions" :key="suggestion" type="button" :aria-pressed="text === suggestion" @click="text = suggestion">{{ suggestion }}</button>
    </div>
    <div v-if="location" class="location-picked">
      <span><Check :size="15" aria-hidden="true" /> Точка на карте выбрана</span>
      <button type="button" class="location-remove" @click="clearPoint">Убрать</button>
    </div>

    <div v-if="expanded" :id="id + '-maps'" class="location-panel" role="group" aria-label="Выбор карты">
      <div class="location-panel-header">
        <strong>Место встречи</strong>
        <button type="button" class="location-close" aria-label="Отменить выбор места" @click="close(true)"><X :size="19" aria-hidden="true" /></button>
      </div>
      <button v-if="apiKey" type="button" class="location-search" :aria-pressed="searchEnabled" @click="searchEnabled = !searchEnabled">{{ searchEnabled ? 'Остановить поиск' : 'Найти адрес по тексту' }}</button>
      <p v-if="searchEnabled" class="location-note">Введите адрес в поле выше. Поиск через Geoapify.</p>
      <p v-if="searchState === 'loading'" class="location-note" role="status">Ищем адрес…</p>
      <p v-else-if="searchState === 'empty'" class="location-note" role="status">Адрес не найден — можно сохранить своё название.</p>
      <p v-else-if="searchState === 'error'" class="location-note" role="status">Поиск недоступен — можно сохранить своё название.</p>
      <button v-for="result in results" :key="result.latitude + ',' + result.longitude + result.address" type="button" class="location-result" @click="chooseAddress(result)">{{ result.address }}</button>
      <p class="location-note">При выборе точки её координаты передаются сервису определения адреса.</p>
      <component :is="mapComponent" v-if="mapComponent" :location="draft" :api-key="apiKey" @select="selectPoint" />
      <p v-else-if="mapLoadState === 'loading'" class="location-map-state" role="status">Загружаем карту…</p>
      <div v-else-if="mapLoadState === 'error'" class="location-map-state" role="status">
        <p>Не удалось загрузить карту. Можно указать место текстом. Если повтор не поможет, обновите страницу.</p>
        <button type="button" class="location-search" @click="loadMap">Повторить загрузку карты</button>
      </div>
      <p v-if="draft?.address" class="location-address">{{ draft.address }}</p>
      <p v-if="reverseState === 'loading'" class="location-note" role="status">Определяем адрес…</p>
      <button v-if="draft && !draft.address && reverseState !== 'loading'" type="button" class="location-search" @click="reverse">Повторить поиск адреса</button>
      <p v-if="reverseState === 'empty' || reverseState === 'error'" class="location-note" role="status">Адрес не найден. Точку всё равно можно выбрать.</p>
      <button v-if="draft?.address && text !== draft.address.slice(0, 120) && draftLabel === null" type="button" class="location-search" @click="draftLabel = draft.address.slice(0, 120)">Подставить найденный адрес</button>
      <button type="button" class="location-confirm" :disabled="!draft || reverseState === 'loading'" @click="confirm"><Check :size="17" aria-hidden="true" /> Выбрать это место</button>
    </div>
  </div>
</template>

<style scoped>
.location-field{display:grid;gap:7px;min-width:0;width:100%;text-align:left;color:var(--ink)}
.location-input-wrap{position:relative;display:flex;align-items:center;min-width:0}
.location-input{padding-inline-end:calc(2 * var(--ui-target-size) + 10px);min-width:0}
.location-icon{position:absolute;display:grid;place-items:center;width:var(--ui-target-size);height:var(--ui-target-size);border-radius:var(--ui-control-radius);color:var(--brand-primary);transition:background-color var(--ui-motion-fast) ease}
.location-icon:hover,.location-trigger[aria-expanded=true]{background:var(--occasion-soft,#f0e9ed)}
.location-trigger{inset-inline-end:3px}.location-clear{inset-inline-end:calc(var(--ui-target-size) + 4px);color:var(--muted)}
.location-panel{display:grid;gap:9px;padding:12px;border:1px solid var(--line);border-radius:16px;background:var(--surface,#fff);box-shadow:0 8px 24px #30252a0b;min-width:0}
.location-map-state{display:grid;align-content:center;justify-items:start;gap:6px;min-height:140px;padding:12px;border:1px solid var(--line);border-radius:14px;color:var(--muted);font-size:.8rem}
.location-map-state p{margin:0}
.location-panel-header{display:flex;align-items:center;justify-content:space-between;font-size:.9rem}
.location-close{display:grid;place-items:center;width:var(--ui-target-size);height:var(--ui-target-size);border-radius:10px;color:var(--brand-primary)}
.location-note,.location-address{margin:0;font-size:.76rem;line-height:1.45;color:var(--muted);overflow-wrap:anywhere}
.location-suggestions{display:flex;flex-wrap:wrap;gap:6px}
.location-suggestions button{border:1px solid var(--line);border-radius:10px;padding:6px 10px;min-height:34px;max-width:100%;overflow-wrap:anywhere;font-size:.8rem;transition:border-color .26s ease,background-color .26s ease,color .26s ease}
.location-suggestions button:hover,.location-suggestions button[aria-pressed=true]{border-color:var(--brand-primary);background:var(--occasion-soft,#f0e9ed);color:var(--brand-primary)}
.location-search,.location-remove{font-size:.78rem;color:var(--brand-primary);text-decoration:underline;text-underline-offset:3px;justify-self:start;padding:5px 0}
.location-result{padding:9px;border-radius:10px;background:var(--occasion-soft,#f0e9ed);color:var(--brand-primary);font-size:.84rem;text-align:left;overflow-wrap:anywhere}
.location-confirm{display:flex;align-items:center;justify-content:center;gap:7px;min-height:var(--ui-target-size);border-radius:var(--ui-control-radius);padding:10px;background:var(--brand-primary);color:#fff;font-weight:700;font-size:.85rem;transition:opacity .2s ease}
.location-confirm:disabled{opacity:.45;cursor:default}
.location-picked,.location-picked span{display:flex;align-items:center;gap:5px;font-size:.75rem;color:var(--brand-primary)}
.location-picked{justify-content:space-between;flex-wrap:wrap}
@media(prefers-reduced-motion:reduce){.location-icon,.location-suggestions button,.location-confirm{transition:none}}
</style>
