<script setup lang="ts">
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
const filter = ref('')
const error = ref('')
const busy = ref(false)
const target = ref<AdminInvitation | null>(null)
const dialog = ref(false)
async function load() { try { error.value = ''; const result = await $fetch<AdminPage<AdminInvitation>>('/api/admin/invitations', { query: { limit: 30, offset: offset.value, status: filter.value || undefined } }); rows.value = result.items; total.value = result.total } catch { error.value = 'Не удалось загрузить список.' } }
onMounted(load)
async function revoke() {
  if (!target.value || busy.value) return
  busy.value = true
  try { await $fetch('/api/admin/invitations/' + target.value.id + '/revoke', { method: 'POST', body: { revision: target.value.revision } }); dialog.value = false; await load() }
  catch { error.value = 'Не удалось отключить ссылку.' }
  finally { busy.value = false }
}
</script>
<template>
  <main class="admin-page">
    <div class="section-heading"><h1>Открытки</h1><p>Личные тексты, ссылки и ответы не раскрываются.</p></div>
    <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
    <section class="editor-panel editor-content"><label class="field">Статус<select v-model="filter" class="ui-input" @change="offset = 0; load()"><option value="">Все</option><option v-for="(label, value) in statusLabels" :key="value" :value="value">{{ label }}</option></select></label><p>Всего: {{ total }}</p><p v-if="!rows.length">Открыток пока нет.</p><article v-for="row in rows" :key="row.id" class="admin-record"><div><strong>{{ statusLabels[row.status] }}</strong><small>{{ row.id }}</small><small>{{ row.responded_at ? 'Есть ответ' : row.opened_at ? 'Открыта' : 'Не открыта' }}</small></div><BaseButton v-if="row.status === 'published'" variant="secondary" @click="target = row; dialog = true">Отключить ссылку</BaseButton></article><div class="analytics-toolbar"><BaseButton variant="secondary" :disabled="offset === 0 || busy" @click="offset -= 30; load()">Назад</BaseButton><BaseButton variant="secondary" :disabled="offset + 30 >= total || busy" @click="offset += 30; load()">Далее</BaseButton></div></section>
    <BaseDialog v-model="dialog" title="Отключить ссылку"><p>Получатель потеряет доступ к открытке.</p><BaseButton :disabled="busy" @click="revoke">Подтвердить</BaseButton><BaseButton variant="secondary" @click="dialog = false">Отмена</BaseButton></BaseDialog>
  </main>
</template>
