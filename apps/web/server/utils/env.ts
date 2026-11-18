import { z } from 'zod'

// Variables d'environnement du serveur, validées au premier usage.
// Une valeur manquante produit une erreur claire au lieu d'un comportement silencieux.
const serverEnvSchema = z.object({
  DATABASE_URL: z.url(),
  BETTER_AUTH_SECRET: z.string().min(32, 'BETTER_AUTH_SECRET doit faire au moins 32 caractères'),
  BETTER_AUTH_URL: z.url(),
  GOOGLE_CLIENT_ID: z.string().min(1, 'GOOGLE_CLIENT_ID manquant (voir README)'),
  GOOGLE_CLIENT_SECRET: z.string().min(1, 'GOOGLE_CLIENT_SECRET manquant (voir README)'),
  TURNSTILE_SECRET_KEY: z.string().min(1, 'TURNSTILE_SECRET_KEY manquant (voir .env.example)'),
  FREE_PAGES_PER_MONTH: z.coerce.number().int().positive().default(10),
  S3_ENDPOINT: z.url(),
  S3_REGION: z.string().min(1),
  S3_BUCKET: z.string().min(1),
  S3_ACCESS_KEY: z.string().min(1),
  S3_SECRET_KEY: z.string().min(1),
  WORKER_URL: z.url(),
  WEB_URL: z.url(),
  INTERNAL_CALLBACK_SECRET: z
    .string()
    .min(32, 'INTERNAL_CALLBACK_SECRET doit faire au moins 32 caractères'),
})

export type ServerEnv = z.infer<typeof serverEnvSchema>

let cached: ServerEnv | undefined

export function useServerEnv(): ServerEnv {
  if (!cached) {
    const result = serverEnvSchema.safeParse(process.env)
    if (!result.success) {
      throw new Error(`Configuration invalide dans .env :\n${z.prettifyError(result.error)}`)
    }
    cached = result.data
  }
  return cached
}
