<script setup lang="ts">
import QRCode from 'qrcode'
import { QrCode, Download, Share2, Send } from '@lucide/vue'
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseDialog from '~/components/ui/BaseDialog.vue'
import BaseNotice from '~/components/ui/BaseNotice.vue'

const { displayName } = useBranding()
type TelegramNotice = { text: string, kind: 'info' | 'error' | 'success' }
const props = defineProps<{ url: string, sendTelegram?: () => Promise<TelegramNotice | undefined>, sharing?: boolean }>()
const open = ref(false)
const image = ref('')
const svg = ref('')
const card = ref('')
const file = shallowRef<File | null>(null)
const failed = ref(false)
const notice = ref('')
const telegramNotice = ref<TelegramNotice>()
const canShareFile = ref(false)
let generation = 0

async function makeCard(raw: string): Promise<Blob> {
  const bitmap = new Image()
  bitmap.src = raw
  await bitmap.decode()
  await document.fonts.ready
  const canvas = document.createElement('canvas')
  canvas.width = 760
  canvas.height = 860
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas unavailable')
  ctx.fillStyle = '#faeff3'; ctx.fillRect(0, 0, 760, 860)
  ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.roundRect(26, 26, 708, 808, 40); ctx.fill()
  ctx.textAlign = 'center'; ctx.fillStyle = '#a8295e'; ctx.font = '700 42px Fredoka Variable, sans-serif'
  ctx.fillText(displayName.value, 380, 95, 650)
  ctx.fillStyle = '#352630'; ctx.font = '800 40px Nunito Variable, sans-serif'
  ctx.fillText('Псс… это для тебя!', 380, 168)
  ctx.imageSmoothingEnabled = false
  ctx.drawImage(bitmap, 140, 204, 480, 480)
  ctx.fillStyle = '#a8295e'; ctx.font = '800 32px Nunito Variable, sans-serif'
  ctx.fillText('Наведи камеру', 380, 741)
  ctx.fillStyle = '#6e5966'; ctx.font = '600 23px Nunito Variable, sans-serif'
  ctx.fillText('Внутри тебя ждёт сюрприз', 380, 786)
  return await new Promise<Blob>((resolve, reject) => canvas.toBlob(blob => blob ? resolve(blob) : reject(new Error('PNG unavailable')), 'image/png'))
}
function clear() {
  if (card.value) URL.revokeObjectURL(card.value)
  image.value = ''; svg.value = ''; card.value = ''; file.value = null; notice.value = ''; canShareFile.value = false
  telegramNotice.value = undefined
}
async function show() {
  const version = ++generation
  clear(); failed.value = false; open.value = true
  try {
    const [raw, vector] = await Promise.all([
      QRCode.toDataURL(props.url, { width: 480, margin: 4, errorCorrectionLevel: 'M' }),
      QRCode.toString(props.url, { type: 'svg', margin: 4, errorCorrectionLevel: 'M' }),
    ])
    if (version !== generation) return
    image.value = raw
    svg.value = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(vector)
    const blob = await makeCard(raw)
    if (version !== generation) return
    card.value = URL.createObjectURL(blob)
    file.value = new File([blob], 'lovrenta-invitation.png', { type: 'image/png' })
    canShareFile.value = !!navigator.share && !!navigator.canShare?.({ files: [file.value] })
  } catch {
    if (version === generation) {
      if (image.value) notice.value = 'Фирменная карточка недоступна. Обычный QR можно скачать.'
      else failed.value = true
    }
  }
}
async function shareFile() {
  if (!file.value || !canShareFile.value) return
  try { await navigator.share({ files: [file.value], title: 'Для тебя сюрприз!' }) }
  catch (err) { if ((err as Error).name !== 'AbortError') notice.value = 'Не удалось отправить картинку. Скачайте PNG и отправьте его как фото.' }
}
async function shareTelegram() {
  if (!props.sendTelegram || props.sharing) return
  const version = generation
  telegramNotice.value = undefined
  const result = await props.sendTelegram()
  if (version === generation && open.value) telegramNotice.value = result
}
watch(() => props.url, () => { generation++; open.value = false; clear() })
onBeforeUnmount(() => { generation++; clear() })
</script>
<template>
  <BaseButton variant="secondary" @click="show"><QrCode :size="18" /> QR-код открытки</BaseButton>
  <BaseDialog v-model="open" title="Отправить QR-код">
    <p>Отправь картинку или покажи её получателю. В QR — та же ссылка, PIN и время открытия сохраняются.</p>
    <div v-if="image" class="qr-card-preview">
      <strong>Псс… это для тебя!</strong>
      <img :src="image" alt="QR-код ссылки на открытку" width="280" height="280" class="qr-image">
      <span>Наведи камеру — внутри сюрприз.</span>
    </div>
    <p v-else-if="failed" role="alert">Не удалось создать QR-код. Скопируйте ссылку.</p>
    <p v-else role="status">Создаём QR-код…</p>
    <BaseNotice v-if="notice" kind="info">{{ notice }}</BaseNotice>
    <BaseNotice v-if="telegramNotice" :kind="telegramNotice.kind">{{ telegramNotice.text }}</BaseNotice>
    <div v-if="image" class="qr-actions">
      <BaseButton v-if="sendTelegram" :loading="sharing" @click="shareTelegram"><Send :size="17" /> Отправить QR в Telegram</BaseButton>
      <BaseButton v-if="canShareFile" variant="secondary" @click="shareFile"><Share2 :size="17" /> Поделиться картинкой</BaseButton>
      <a v-if="card" :href="card" download="lovrenta-invitation.png" class="ui-button ui-button--primary"><Download :size="17" /> Скачать открытку с QR</a>
      <a :href="image" download="lovrenta-qr.png" class="ui-button ui-button--secondary">Скачать PNG</a>
      <a v-if="svg" :href="svg" download="lovrenta-qr.svg" class="ui-button ui-button--secondary">Скачать SVG</a>
    </div>
  </BaseDialog>
</template>
<style scoped>
.qr-card-preview{display:grid;justify-items:center;gap:8px;padding:16px;background:#faeff3;border-radius:22px;text-align:center;color:#352630}.qr-card-preview strong{font-size:1.15rem;color:#a8295e}.qr-card-preview span{font-size:.85rem;color:#6e5966}.qr-image{width:min(100%,280px);height:auto;background:white;border-radius:12px}.qr-actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.qr-actions>:is(button,a[download="lovrenta-invitation.png"]){grid-column:1/-1}.qr-actions>a:only-child{grid-column:1/-1}.qr-actions>a[download="lovrenta-qr.png"]:last-child{grid-column:1/-1}.qr-actions>.ui-button{width:100%;min-width:0;padding-inline:10px}@media(max-width:360px){.qr-actions{grid-template-columns:minmax(0,1fr)}}
</style>
