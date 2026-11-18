import * as Sentry from '@sentry/nuxt'

// Chargé avant la configuration Nuxt : seul process.env est disponible ici.
const dsn = process.env.NUXT_PUBLIC_SENTRY_DSN ?? ''

// Mêmes règles RGPD que côté navigateur : aucune donnée personnelle envoyée.
Sentry.init({
  dsn,
  enabled: dsn.length > 0,
  tracesSampleRate: 0.1,
  dataCollection: {
    userInfo: false,
    cookies: false,
    httpHeaders: false,
    httpBodies: [],
    urlQueryParams: false,
  },
})
