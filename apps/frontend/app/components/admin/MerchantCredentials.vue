<script setup lang="ts">
import { KeyRound, RefreshCw } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'
import BasePasswordField from '~/components/ui/BasePasswordField.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import { paymentModeLabels, type MerchantCredentialConfig, type MerchantCredentialStatus } from '#shared/types/payments'

const emit = defineEmits<{ saved: [] }>()
const config = ref<MerchantCredentialConfig | null>(null)
const selected = ref<MerchantCredentialStatus | null>(null)
const dialog = ref(false)
const shop = ref('')
const key = ref('')
const password = ref('')
const busy = ref(false)
const loading = ref(false)
const error = ref('')
const success = ref('')
const options = { retry: 0, timeout: 30000 } as const

function clearSecrets() { key.value = ''; password.value = '' }
watch(dialog, open => { if (!open) { clearSecrets(); error.value = '' } })
onBeforeUnmount(clearSecrets)
async function load() {
  if (loading.value || busy.value) return
  loading.value = true; error.value = ''
  try { config.value = await $fetch<MerchantCredentialConfig>('/api/admin/payments/credentials', options) }
  catch { error.value = 'Не удалось загрузить настройки подключения.' }
  finally { loading.value = false }
}
function edit(row: MerchantCredentialStatus) {
  selected.value = row; shop.value = row.shop_id ?? ''; clearSecrets()
  error.value = ''; success.value = ''; dialog.value = true
}
async function save() {
  const row = selected.value
  if (!row || busy.value || !key.value || !password.value || !/^\d{1,64}$/.test(shop.value)) return
  busy.value = true; error.value = ''; success.value = ''
  const body = { shop_id: shop.value, secret_key: key.value, password: password.value, revision: row.revision }
  clearSecrets()
  try {
    await $fetch('/api/admin/payments/credentials/' + row.mode, { ...options, method: 'PUT', body })
    dialog.value = false; success.value = 'Ключ проверен и сохранён.'
  } catch (caught) {
    const status = (caught as { statusCode?: number }).statusCode
    error.value = status === 401 ? 'Неверный пароль или сессия недействительна.'
      : status === 409 ? 'Настройки изменились или предыдущий магазин нужен для существующих заказов.'
      : status === 422 ? 'ЮKassa не подтвердила ключ. Проверьте магазин и тип ключа.'
      : 'Не удалось сохранить ключ. Повторите запрос.'
  } finally {
    body.secret_key = ''; body.password = ''; busy.value = false
  }
  if (!dialog.value) { await load(); emit('saved') }
}
onMounted(load)
</script>

<template>
  <section class="editor-panel editor-content">
    <div class="admin-record">
      <div><h2>Подключение платежей</h2><small>Ключи проверяются через API и хранятся в зашифрованном виде.</small></div>
      <BaseButton icon-only variant="secondary" :loading="loading" :disabled="busy" title="Обновить подключение" aria-label="Обновить подключение" @click="load"><RefreshCw :size="18" aria-hidden="true" /></BaseButton>
    </div>
    <BaseNotice v-if="error && !dialog" kind="error">{{ error }}</BaseNotice>
    <BaseNotice v-if="success" kind="success">{{ success }}</BaseNotice>
    <template v-if="config">
      <p>Текущий режим: {{ paymentModeLabels[config.active_mode] }}</p>
      <BaseNotice v-if="!config.editable && config.shops.length" kind="info">Для настройки ключей необходимо подключить серверное хранилище секретов.</BaseNotice>
      <article v-for="row in config.shops" :key="row.mode" class="admin-record">
        <div><strong>{{ paymentModeLabels[row.mode] }}</strong><small>{{ row.configured ? 'Ключ настроен · магазин ' + row.shop_id : 'Ключ не настроен' }}</small><small v-if="config.deployment_target !== row.mode">Приём в этом окружении не активирован.</small></div>
        <BaseButton variant="secondary" :disabled="busy || loading || !config.editable" @click="edit(row)"><KeyRound :size="18" aria-hidden="true" />{{ row.configured ? 'Заменить ключ' : 'Настроить' }}</BaseButton>
      </article>
      <p><strong>Telegram Stars:</strong> {{ config.telegram_configured ? 'Бот настроен' : 'Бот не настроен' }}. Использует токен бота из серверной конфигурации, отдельный платёжный ключ не требуется.</p>
    </template>
    <BaseDialog v-model="dialog" :title="selected ? paymentModeLabels[selected.mode] : 'Подключение'" :close-disabled="busy">
      <form class="editor-content" @submit.prevent="save">
        <label class="field">ID магазина<input v-model="shop" class="ui-input" inputmode="numeric" maxlength="64" pattern="[0-9]+" required :disabled="busy" autocomplete="off"></label>
        <BasePasswordField v-model="key" label="Секретный ключ ЮKassa" :placeholder="selected?.mode === 'yookassa_test' ? 'test_…' : 'live_…'" autocomplete="new-password" required maxlength="256" :disabled="busy" />
        <BasePasswordField v-model="password" label="Текущий пароль администратора" autocomplete="current-password" required :disabled="busy" />
        <p>Проверка не создаёт платежей. Сохранение ключа не снимает серверные ограничения боевого режима.</p>
        <BaseNotice v-if="error" kind="error">{{ error }}</BaseNotice>
        <BaseButton type="submit" :loading="busy" :disabled="!shop || !key || !password">Проверить и сохранить</BaseButton>
        <BaseButton variant="secondary" :disabled="busy" @click="dialog = false">Отмена</BaseButton>
      </form>
    </BaseDialog>
  </section>
</template>
