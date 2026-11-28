<script setup lang="ts">
import { ArrowRight, Heart, Gift, Flower2, Sparkles, PenLine, Send } from '@lucide/vue'
import SiteHeader from '~/components/layout/SiteHeader.vue'
import DecorativeBackground from '~/components/preview/DecorativeBackground.vue'
import MotionToggle from '~/components/preview/MotionToggle.vue'
import InvitationCard from '~/components/preview/InvitationCard.vue'
import { rubles, type PaymentConfig } from '#shared/types/payments'
const icons = { heart: Heart, gift: Gift, flower: Flower2 }
const { categories, draft, selectCategory, selected } = await useCatalog()
const { branding } = useBranding()
const { data: payment } = await useFetch<PaymentConfig>('/api/payments/config', { server: false })
const price = computed(() => payment.value ? rubles(payment.value.tariff.amount_minor) : '400 ₽')
</script>

<template>
  <div class="ambient-page">
    <DecorativeBackground :config="draft.background" page />
    <SiteHeader />
  <main class="site-shell">
    <section class="hero">
      <div class="hero-copy">
        <span class="eyebrow"><Sparkles :size="15" aria-hidden="true" /> Для важных моментов</span>
        <h1>Слова, которые<br class="desktop-break"> остаются <em>в сердце.</em></h1>
        <p>Создайте приглашение на свидание или поздравление. Добавьте свои слова и медиа, отправьте ссылку — а дату, время и место свидания пусть выберет получатель.</p>
        <NuxtLink to="/constructor" class="ui-button ui-button--primary hero-action">Попробовать конструктор <ArrowRight :size="19" aria-hidden="true" /></NuxtLink>
        <span class="demo-note">Публикация — {{ price }} · ссылка на 30 дней</span>
      </div>
      <div class="hero-art"><InvitationCard v-if="selected" :draft="draft" /></div>
    </section>
    <MotionToggle />
    <section class="section-block" aria-labelledby="categories-title">
      <div class="section-heading"><p class="eyebrow">Поводы</p><h2 id="categories-title">Для каждого особенного дня</h2></div>
      <div class="category-grid">
        <button v-for="item in categories" :key="item.id" type="button" class="category-card" :aria-pressed="draft.category === item.id" @click="selectCategory(item.id)">
          <span class="category-icon"><component :is="icons[item.icon]" :size="24" aria-hidden="true" /></span>
          <strong>{{ item.label }}</strong><span>{{ item.description }}</span>
          <ArrowRight class="category-arrow" :size="18" aria-hidden="true" />
        </button>
      </div>
    </section>
    <section class="section-block how-section" aria-labelledby="how-title">
      <div class="section-heading"><p class="eyebrow">Просто и понятно</p><h2 id="how-title">От идеи до послания</h2></div>
      <div class="how-grid">
        <div><Sparkles :size="25" /><h3>Выберите стиль</h3><p>Найдите подходящее настроение.</p></div>
        <div><PenLine :size="25" /><h3>Добавьте слова</h3><p>Сделайте послание личным.</p></div>
        <div><Send :size="25" /><h3>Посмотрите результат</h3><p>Проверьте послание, оплатите публикацию и отправьте ссылку.</p></div>
      </div>
    </section>
  </main>
  <footer class="site-shell site-footer">Демонстрационная версия интерфейса<a v-if="branding.contactEmail" :href="'mailto:' + branding.contactEmail" class="footer-contact">{{ branding.contactEmail }}</a></footer>
  </div>
</template>
