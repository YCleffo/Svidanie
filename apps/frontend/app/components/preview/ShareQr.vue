<script setup lang="ts">
import QRCode from 'qrcode'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'

const props = defineProps<{ url: string }>()
const open = ref(false)
const image = ref('')
const failed = ref(false)
let generation = 0
async function show() {
  const version = ++generation
  image.value = ''; failed.value = false; open.value = true
  try {
    const value = await QRCode.toDataURL(props.url, { width: 480, margin: 4, errorCorrectionLevel: 'M' })
    if (version === generation) image.value = value
  } catch { if (version === generation) failed.value = true }
}
watch(() => props.url, () => { generation++; open.value = false; image.value = '' })
</script>
<template>
  <BaseButton variant="secondary" @click="show">QR-код открытки</BaseButton>
  <BaseDialog v-model="open" title="Поделиться открыткой">
    <p>Покажи QR-код получателю или сохрани картинку. Код содержит ту же ссылку; PIN по-прежнему требуется, если установлен.</p>
    <img v-if="image" :src="image" alt="QR-код ссылки на открытку" width="280" height="280" class="qr-image">
    <p v-else-if="failed" role="alert">Не удалось создать QR-код. Скопируйте ссылку.</p>
    <p v-else role="status">Создаём QR-код…</p>
    <a v-if="image" :href="image" download="loventra-qr.png" class="ui-button ui-button--primary">Скачать PNG</a>
    <BaseButton variant="secondary" @click="open = false">Закрыть окно</BaseButton>
  </BaseDialog>
</template>
<style scoped>
.qr-image { width:min(100%,280px);height:auto;margin:auto;background:white;border-radius:12px }
</style>
