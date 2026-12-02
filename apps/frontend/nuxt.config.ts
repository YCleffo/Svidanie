import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  runtimeConfig: { photonReverseUrl: "", backendOrigin: "http://backend:8000", public: { siteOrigin: "", indexPublic: "false", geoapifyKey: "" } },
  modules: ['@nuxt/eslint'],
  css: ['@fontsource-variable/fredoka', '@fontsource-variable/nunito', '~/assets/css/main.css'],
  vite: { plugins: [tailwindcss()] },
  devtools: { enabled: false },
  typescript: {
    strict: true,
    nodeTsConfig: {
      include: ['../playwright.config.ts', '../vitest.config.ts', '../e2e/**/*.ts', '../tests/**/*.ts'],
      compilerOptions: { types: ['node'] },
    },
  },
  app: { head: { htmlAttrs: { lang: 'ru' } } },
})
