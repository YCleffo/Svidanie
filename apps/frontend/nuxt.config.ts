import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  modules: ['@nuxt/eslint'],
  css: ['~/assets/css/main.css'],
  vite: { plugins: [tailwindcss()] },
  devtools: { enabled: false },
  typescript: { strict: true },
  app: { head: { title: 'Svidanie', htmlAttrs: { lang: 'ru' } } },
})
