import { isError } from 'h3'

// Journalise chaque appel d'API : méthode, chemin (sans paramètres), statut et durée.
const logger = useLogger('http')

export default defineNitroPlugin((nitroApp) => {
  nitroApp.hooks.hook('request', (event) => {
    event.context.requestStartedAt = performance.now()
  })

  nitroApp.hooks.hook('afterResponse', (event) => {
    if (!event.path.startsWith('/api/')) return
    const startedAt = event.context.requestStartedAt
    logger.info('request', {
      method: event.method,
      path: event.path.split('?')[0],
      status: getResponseStatus(event),
      durationMs: typeof startedAt === 'number' ? Math.round(performance.now() - startedAt) : null,
    })
  })

  // Les erreurs client (4xx : non connecté, captcha invalide…) sont normales : simple avertissement.
  // Seules les erreurs serveur (5xx) sont de vraies erreurs.
  nitroApp.hooks.hook('error', (error, { event }) => {
    const status = isError(error) ? error.statusCode : 500
    const fields = { method: event?.method, path: event?.path.split('?')[0], status, error }
    if (status < 500) logger.warn('client error', fields)
    else logger.error('server error', fields)
  })
})
