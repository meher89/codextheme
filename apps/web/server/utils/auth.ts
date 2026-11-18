import { betterAuth } from 'better-auth'
import { drizzleAdapter } from 'better-auth/adapters/drizzle'
import type { H3Event } from 'h3'

function createAuth() {
  const env = useServerEnv()
  return betterAuth({
    baseURL: env.BETTER_AUTH_URL,
    secret: env.BETTER_AUTH_SECRET,
    database: drizzleAdapter(useDb(), { provider: 'pg', schema }),
    // MVP : connexion Google uniquement (pas d'e-mail + mot de passe).
    emailAndPassword: { enabled: false },
    socialProviders: {
      google: {
        clientId: env.GOOGLE_CLIENT_ID,
        clientSecret: env.GOOGLE_CLIENT_SECRET,
      },
    },
  })
}

let instance: ReturnType<typeof createAuth> | undefined

export function useAuth() {
  instance ??= createAuth()
  return instance
}

export type AuthUser = ReturnType<typeof createAuth>['$Infer']['Session']['user']

// À appeler au début de chaque route API protégée : renvoie l'utilisateur ou une erreur 401.
export async function requireUser(event: H3Event): Promise<AuthUser> {
  const session = await useAuth().api.getSession({ headers: event.headers })
  if (!session?.user) {
    throw createError({ statusCode: 401, statusMessage: 'Unauthorized' })
  }
  return session.user
}
