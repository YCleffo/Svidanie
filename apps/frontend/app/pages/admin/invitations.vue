<script setup lang="ts">
import AdminPageHeader from '~/components/layout/AdminPageHeader.vue'
import { RefreshCw } from '@lucide/vue'
import BasePagination from '~/components/ui/BasePagination.vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import type { AdminPage } from '#shared/types/admin'
import { statusLabels, type AdminInvitation } from '#shared/types/invitations'
definePageMeta({ layout: 'admin' })
useHead({ title: 'Открытки' })
const rows = ref<AdminInvitation[]>([])
const total = ref(0)
const offset = ref(0)
const pageSize = ref(15)
const filter = ref('')
const error = ref('')
const busy = ref(false)
const loading = ref(false)
const listError = ref('')
const target = ref<AdminInvitation | null>(null)
const dialog = ref(false)
async function load() {
  if (loading.value) return
  loading.value = true; listError.value = ''
  try {
    let result = await $fetch<AdminPage<AdminInvitation>>('/api/admin/invitations', { query: { limit: pageSize.value, offset: offset.value, status: filter.value || undefined } })
    if (!result.items.length && offset.value > 0 && result.total > 0) {
      offset.value = Math.max(0, Math.floor((result.total - 1) / pageSize.value) * pageSize.value)
      result = await $fetch<AdminPage<AdminInvitation>>('/api/admin/invitations', { query: { limit: pageSize.value, offset: offset.value, status: filter.value || undefined } })
    }
    rows.value = result.items; total.value = result.total
  } catch { listError.value = 'Не удалось загрузить список.' }
  finally { loading.value = false }
}
onMounted(load)
async function revoke() {
  if (!target.value || busy.value || loading.value || listError.value) return
  busy.value = true; error.value = ''
  try { await $fetch('/api/admin/invitations/' + target.value.id + '/revoke', { method: 'POST', body: { revision: target.value.revision } }); dialog.value = false; await load() }
  catch { error.value = 'Не удалось отключить ссылку.' }
  finally { busy.value = false }
}
</script>
<template>
  <main class="admin-page">
    <AdminPageHeader title="Открытки" description="Личные тексты, ссылки и ответы не раскрываются.">
      <template #actions><BaseButton icon-only variant="secondary" :loading="loading" :disabled="busy" aria-label="Обновить" title="Обновить" @click="load"><RefreshCw :size="19" aria-hidden="true" /></BaseButton></template>
    </AdminPageHeader>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content"><label class="field">Статус<select v-model="filter" class="ui-input" :disabled="loading || busy" @change="offset = 0; load()"><option value="">Все</option><option v-for="(label, value) in statusLabels" :key="value" :value="value">{{ label }}</option></select></label><BaseNotice v-if="listError" kind="error">{{ listError }}</BaseNotice><BaseButton v-if="listError" variant="secondary" :disabled="loading || busy" @click="load">Повторить загрузку</BaseButton><p v-if="loading" role="status">Загрузка открыток…</p><p v-else-if="!listError">Всего: {{ total }}</p><p v-if="!loading && !listError && !rows.length">Открыток пока нет.</p><article v-for="row in rows" :key="row.id" class="admin-record"><div><strong>{{ statusLabels[row.status] }}</strong><small>{{ row.id }}</small><small>{{ row.responded_at ? 'Есть ответ' : row.opened_at ? 'Открыта' : 'Не открыта' }}</small></div><BaseButton v-if="row.status === 'published'" variant="secondary" :disabled="loading || busy || !!listError" @click="target = row; dialog = true">Отключить ссылку</BaseButton></article><BasePagination :total="total" :offset="offset" :limit="pageSize" :disabled="busy || loading || !!listError" label="Страницы" @change="offset = $event.offset; pageSize = $event.limit; load()" /></section>
    <BaseDialog v-model="dialog" title="Отключить ссылку"><p>Получатель потеряет доступ к открытке.</p><BaseButton :loading="busy" @click="revoke">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
