<script setup lang="ts">
import BaseButton from '~/components/ui/BaseButton.vue'
import BaseSwitch from '~/components/ui/BaseSwitch.vue'
import type { Community } from '#shared/types/community'
import { communityStatus } from '#shared/types/community'
const route = useRoute()
const state = ref<Community | null>(null)
const alias = ref('Гость')
const body = ref('')
const rating = ref(5)
const consent = ref(false)
const description = ref('')
const code = ref(typeof route.query.ref === 'string' && /^[a-f0-9]{24}$/.test(route.query.ref) ? route.query.ref : '')
const busy = ref(false)
const message = ref('')
const error = ref('')
const origin = ref('')
const botUsername = ref('')
const telegramReferral = computed(() => botUsername.value && state.value?.partner?.code ? 'https://t.me/' + botUsername.value + '?startapp=ref_' + state.value.partner.code : '')
async function load() { state.value = await $fetch('/api/community/me') }
onMounted(async () => {
  origin.value = location.origin
  try {
    await load()
    const info = await $fetch<{ telegram_bot_username?: string | null }>('/api/identity/status').catch(() => null)
    botUsername.value = info?.telegram_bot_username ?? ''
    if (state.value?.review) {
      alias.value = state.value.review.alias; body.value = state.value.review.body; rating.value = state.value.review.rating
    }
  } catch { error.value = 'Не удалось загрузить данные сообщества.' }
})
async function perform(fn: () => Promise<unknown>, success: string) {
  if (busy.value) return
  busy.value = true; error.value = ''; message.value = ''
  try { await fn(); await load(); message.value = success }
  catch { error.value = 'Действие недоступно. Проверьте данные, статус заявки или покупки.' }
  finally { busy.value = false }
}
async function sendReview() {
  if (!consent.value) return
  await perform(() => $fetch('/api/community/review', { method: 'PUT', body: { alias: alias.value, body: body.value, rating: rating.value, publish_consent: true } }), 'Отзыв передан на модерацию.')
  consent.value = false
}
const referralUrl = computed(() => state.value?.partner?.code ? origin.value + '/partners?ref=' + state.value.partner.code : '')
</script>
<template>
  <section class="editor-panel editor-content">
    <h2>Отзывы и партнёрство</h2>
    <p v-if="error" role="alert">{{ error }}</p><p v-if="message" role="status">{{ message }}</p>
    <template v-if="state">
      <h3>Ваш отзыв</h3>
      <p v-if="state.review">Статус: {{ communityStatus[state.review.status] }}</p>
      <form v-if="state.eligible" class="editor-content" @submit.prevent="sendReview">
        <label class="field">Имя для публикации<input v-model.trim="alias" class="ui-input" required maxlength="40" placeholder="Имя для публикации"></label>
        <label class="field">Оценка<select v-model.number="rating" class="ui-input"><option v-for="n in 5" :key="n" :value="n">{{ n }} из 5</option></select></label>
        <label class="field">Ваш отзыв<textarea v-model.trim="body" class="ui-input" required minlength="10" maxlength="600" placeholder="Поделитесь впечатлениями" /></label>
        <BaseSwitch v-model="consent" semantic-role="checkbox" label="Разрешаю публично показать выбранное имя, оценку и текст после модерации." :disabled="busy" />
        <BaseButton type="submit" :disabled="busy || !consent">Отправить отзыв</BaseButton>
      </form>
      <p v-else>Отзывы доступны после подтверждённой реальной покупки.</p>
      <BaseButton v-if="state.review" variant="secondary" :disabled="busy" @click="perform(() => $fetch('/api/community/review', { method: 'DELETE' }), 'Отзыв удалён.')">Удалить отзыв</BaseButton>
      <h3>Партнёрская программа</h3><p class="demo-note">Данные заявки и привязка приглашения описаны в <NuxtLink to="/privacy" class="back-link">политике конфиденциальности</NuxtLink>.</p>
      <template v-if="state.partner">
        <p>Статус заявки: {{ communityStatus[state.partner.status] }}</p>
        <template v-if="referralUrl"><label class="field">Партнёрская ссылка<input class="ui-input" :value="referralUrl" readonly></label><label v-if="telegramReferral" class="field">Ссылка Telegram<input class="ui-input" :value="telegramReferral" readonly></label><p>Привлечено аккаунтов: {{ state.referred }} · С подтверждённой покупкой: {{ state.conversions }}</p></template>
      </template>
      <form v-else class="editor-content" @submit.prevent="perform(() => $fetch('/api/community/partner', { method: 'POST', body: { description } }), 'Заявка отправлена.')">
        <label class="field">Расскажите, как хотите рекомендовать сервис<textarea v-model.trim="description" class="ui-input" required minlength="10" maxlength="400" placeholder="Расскажите о ваших планах" /></label>
        <BaseButton type="submit" :disabled="busy">Подать заявку</BaseButton>
      </form>
      <p class="demo-note">Вознаграждения и выплаты пока не включены; условия будут объявлены отдельно.</p>
      <form v-if="!state.has_referral && code" class="editor-content" @submit.prevent="perform(() => $fetch('/api/community/referral', { method: 'POST', body: { code } }), 'Приглашение партнёра принято.')">
        <p>Вы пришли по партнёрской ссылке. Привязать её к аккаунту до первого заказа?</p><BaseButton type="submit" :disabled="busy">Принять приглашение партнёра</BaseButton>
      </form>
    </template>
  </section>
</template>
