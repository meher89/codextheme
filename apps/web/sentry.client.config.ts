import * as Sentry from '@sentry/nuxt'

const dsn = useRuntimeConfig().public.sentry.dsn

// Désactivé tant que NUXT_PUBLIC_SENTRY_DSN est vide.
// RGPD : pas de Session Replay, et aucune donnée personnelle (utilisateur, cookies,
// en-têtes, corps des requêtes, paramètres d'URL) n'est envoyée à Sentry.
Sentry.init({
  dsn,
  enabled: Boolean(dsn),
  tracesSampleRate: 0.1,
  dataCollection: {
    userInfo: false,
    cookies: false,
    httpHeaders: false,
    httpBodies: [],
    urlQueryParams: false,
  },
})
