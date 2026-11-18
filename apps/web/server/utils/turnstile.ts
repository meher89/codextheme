import type { H3Event } from 'h3'
import { z } from 'zod'

const SITEVERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'
const MAX_TOKEN_LENGTH = 2048
const TIMEOUT_MS = 5000

const siteverifyResponseSchema = z.object({
  success: z.boolean(),
  'error-codes': z.array(z.string()).default([]),
})

// Vérifie un jeton Turnstile côté serveur. Un jeton n'est valable qu'une fois et 5 minutes.
export async function verifyTurnstileToken(token: unknown, remoteIp?: string): Promise<boolean> {
  if (typeof token !== 'string' || token.length === 0 || token.length > MAX_TOKEN_LENGTH) {
    return false
  }
  const body = new URLSearchParams({ secret: useServerEnv().TURNSTILE_SECRET_KEY, response: token })
  if (remoteIp) body.set('remoteip', remoteIp)

  try {
    const response = await $fetch(SITEVERIFY_URL, {
      method: 'POST',
      body,
      timeout: TIMEOUT_MS,
    })
    const result = siteverifyResponseSchema.parse(response)
    if (!result.success) {
      useLogger('turnstile').warn('Jeton refusé', { errorCodes: result['error-codes'] })
    }
    return result.success
  } catch (error) {
    useLogger('turnstile').error('Vérification Turnstile impossible', { error })
    return false
  }
}

// À appeler dans une route API : lit l'en-tête x-captcha-response et répond 400 si le jeton est invalide.
export async function requireTurnstile(event: H3Event): Promise<void> {
  const token = getHeader(event, 'x-captcha-response')
  const ip = getRequestIP(event, { xForwardedFor: true })
  if (!(await verifyTurnstileToken(token, ip))) {
    throw createError({ statusCode: 400, statusMessage: 'Captcha invalide' })
  }
}
