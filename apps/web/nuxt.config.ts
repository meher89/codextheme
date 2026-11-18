import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  devtools: { enabled: true },

  modules: ['@nuxt/eslint', '@nuxtjs/i18n', '@pinia/nuxt', 'shadcn-nuxt', '@sentry/nuxt/module'],

  css: ['~/assets/css/tailwind.css'],

  vite: {
    plugins: [tailwindcss()],
  },

  typescript: {
    strict: true,
    // Fait vérifier aussi les fichiers d'outillage lancés hors de Nuxt.
    nodeTsConfig: {
      include: ['../drizzle.config.ts', '../sentry.server.config.ts'],
      compilerOptions: { types: ['node'] },
    },
  },

  // Valeurs publiques (visibles par le navigateur). En production, elles se surchargent
  // avec les variables NUXT_PUBLIC_TURNSTILE_SITE_KEY et NUXT_PUBLIC_SENTRY_DSN.
  runtimeConfig: {
    public: {
      turnstileSiteKey: '',
      sentry: { dsn: '' },
    },
  },

  // Interface en français uniquement pour le MVP ; l'anglais s'ajoutera ici plus tard.
  i18n: {
    defaultLocale: 'fr',
    strategy: 'no_prefix',
    locales: [{ code: 'fr', language: 'fr-FR', name: 'Français', file: 'fr.json' }],
  },

  shadcn: {
    prefix: '',
    componentDir: '@/components/ui',
  },

  // Options de build uniquement (envoi des source maps : à configurer avant la production).
  sentry: {
    telemetry: false,
  },
})
