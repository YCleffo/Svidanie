<script setup lang="ts">
import { Plus, Pencil, RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseField from '~/components/ui/BaseField.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseSegmented from '~/components/ui/BaseSegmented.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import BaseTemporalPicker from '~/components/ui/BaseTemporalPicker.vue'
import { localDateTime, utcDateTime } from '#shared/utils/invitation-access'
import type { Promotion } from '#shared/types/payments'

const rows = ref<Promotion[]>([])
const total = ref(0)
const offset = ref(0)
const limit = ref(15)
const busy = ref(false)
const error = ref('')
const open = ref(false)
const code = ref('')
const percent = ref('10')
const maxUses = ref('100')
const scope = ref<'test' | 'live'>('test')
const enabled = ref(true)
const expires = ref('')
const revision = ref(0)
const request = { retry: 0, timeout: 10000 } as const
const valid = computed(() => /^[A-Z0-9][A-Z0-9_-]{2,31}$/.test(code.value.trim().toUpperCase()) && /^\d+$/.test(percent.value) && Number(percent.value) >= 1 && Number(percent.value) <= 90 && /^\d+$/.test(maxUses.value) && Number(maxUses.value) >= 1 && Number(maxUses.value) <= 100000 && (!expires.value || Number.isFinite(Date.parse(expires.value))))
async function load() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const page = await $fetch<{ items: Promotion[], total: number }>('/api/admin/promotions', { ...request, query: { offset: offset.value, limit: limit.value } })
    rows.value = page.items; total.value = page.total
  } catch { error.value = 'Не удалось загрузить промокоды.' }
  finally { busy.value = false }
}
function edit(row?: Promotion) {
  code.value = row?.code ?? ''; percent.value = String(row?.percent ?? 10)
  maxUses.value = String(row?.max_uses ?? 100); scope.value = row?.scope ?? 'test'
  enabled.value = row?.enabled ?? true; expires.value = localDateTime(row?.expires_at ?? null)
  revision.value = row?.revision ?? 0; error.value = ''; open.value = true
}
function page(value: { offset: number, limit: number }) { offset.value = value.offset; limit.value = value.limit; void load() }
async function save() {
  if (busy.value || !valid.value) return
  busy.value = true; error.value = ''
  try {
    await $fetch('/api/admin/promotions/' + encodeURIComponent(code.value.trim().toUpperCase()), { ...request, method: 'PUT', body: {
      percent: Number(percent.value), max_uses: Number(maxUses.value), scope: scope.value,
      enabled: enabled.value, expires_at: utcDateTime(expires.value), revision: revision.value,
    } })
    open.value = false
  } catch { error.value = 'Не удалось сохранить. Проверьте код, срок, лимит и актуальность записи.' }
  finally { busy.value = false }
  if (!open.value) await load()
}
onMounted(load)
</script>
<template>
  <section class="editor-panel editor-content" aria-labelledby="promotions-title">
    <div class="promo-heading"><h2 id="promotions-title">Промокоды</h2><div class="promo-actions">
      <BaseButton icon-only variant="secondary" :disabled="busy" title="Обновить промокоды" aria-label="Обновить промокоды" @click="load"><RefreshCw :size="17" aria-hidden="true" /></BaseButton>
      <BaseButton icon-only :disabled="busy" title="Создать промокод" aria-label="Создать промокод" @click="edit()"><Plus :size="18" aria-hidden="true" /></BaseButton>
    </div></div>
    <p class="demo-note">Скидка на публикацию, одно использование на аккаунт. Незавершённые заказы резервируют лимит.</p>
    <BaseNotice v-if="error && !open" kind="error">{{ error }}</BaseNotice>
    <p v-if="!rows.length && !busy" class="demo-note">Нет промокодов.</p>
    <div v-for="row in rows" :key="row.code" class="admin-record promo-row">
      <div><strong>{{ row.code }} · −{{ row.percent }}%</strong><p>{{ row.scope === 'live' ? 'Боевой' : 'Тестовый' }} · {{ row.enabled ? 'Включён' : 'Отключён' }} · {{ row.used }} / {{ row.max_uses }}</p><small>{{ row.expires_at ? new Date(row.expires_at).toLocaleString('ru-RU') : 'Без срока окончания' }}</small></div>
      <BaseButton icon-only variant="secondary" :disabled="busy" :aria-label="'Изменить ' + row.code" title="Изменить" @click="edit(row)"><Pencil :size="17" aria-hidden="true" /></BaseButton>
    </div>
    <BasePagination :total="total" :offset="offset" :limit="limit" :disabled="busy" @change="page" />
    <BaseDialog v-model="open" :title="revision ? 'Изменить промокод' : 'Создать промокод'" :close-disabled="busy">
      <form class="editor-content" @submit.prevent="save">
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseField v-model="code" label="Промокод" :max-length="32" :readonly="revision > 0" :disabled="busy" required hint="Латиница, цифры, дефис или подчёркивание, от 3 символов." />
        <BaseField v-model="percent" label="Скидка (%)" :max-length="2" :disabled="busy" required hint="От 1 до 90" />
        <BaseField v-model="maxUses" label="Лимит использований" :max-length="6" :disabled="busy" required />
        <BaseSegmented v-model="scope" :options="[{ value: 'test', label: 'Тестовый' }, { value: 'live', label: 'Боевой' }]" label="Среда" :disabled="busy || revision > 0" />
        <BaseTemporalPicker v-model="expires" mode="datetime-local" label="Действует до (местное время)" :disabled="busy" preserve-existing />
        <BaseSwitch v-model="enabled" label="Активен" :disabled="busy" />
        <BaseButton type="submit" :loading="busy" :disabled="!valid" block>Сохранить</BaseButton>
      </form>
    </BaseDialog>
  </section>
</template>
<style scoped>
.promo-heading,.promo-actions,.promo-row{display:flex;align-items:center;justify-content:space-between;gap:8px}.promo-row>div{min-width:0;overflow-wrap:anywhere}.promo-row p,.promo-row small{color:var(--muted)}
</style>
