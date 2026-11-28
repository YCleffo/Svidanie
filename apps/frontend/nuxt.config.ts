import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  runtimeConfig: { backendOrigin: "http://backend:8000" },
  modules: ['@nuxt/eslint'],
  css: ['~/assets/css/main.css'],
  vite: { plugins: [tailwindcss()] },
  devtools: { enabled: false },
  typescript: { strict: true },
  app: { head: { htmlAttrs: { lang: 'ru' } } },
})
