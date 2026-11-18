// Toutes les routes de Better Auth : /api/auth/sign-in/social, /api/auth/callback/google, etc.
export default defineEventHandler((event) => useAuth().handler(toWebRequest(event)))
