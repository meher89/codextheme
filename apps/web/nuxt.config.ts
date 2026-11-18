import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  compatibilityDate: '2026-11-01',
  devtools: { enabled: true },

  modules: [
    '@nuxt/eslint',
    '@nuxtjs/i18n',
    '@pinia/nuxt',
    'shadcn-nuxt',
    // Inutile pendant les tests Vitest, où il tenterait d'écrire des fichiers de build.
    ...(process.env.VITEST ? [] : ['@sentry/nuxt/module']),
  ],

  css: ['~/assets/css/tailwind.css'],

  vite: {
    plugins: [tailwindcss()],
  },

  typescript: {
    strict: true,
    // Tests des composables : vérifiés avec les types de l'application.
    tsConfig: { include: ['../test/nuxt/**/*.ts'] },
    // Fait vérifier aussi les fichiers d'outillage et les tests e2e lancés hors de Nuxt.
    nodeTsConfig: {
      include: [
        '../drizzle.config.ts',
        '../sentry.server.config.ts',
        '../vitest.config.ts',
        '../test/env.ts',
        '../test/e2e/**/*.ts',
      ],
      compilerOptions: { types: ['node'] },
    },
  },

  // Tests du code serveur : vérifiés avec les types du serveur (auto-imports de server/).
  nitro: {
    typescript: { tsConfig: { include: ['../test/unit/**/*.ts'] } },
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
