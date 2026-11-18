import { authClient } from '~/lib/auth-client'

// Session de l'utilisateur, compatible avec le rendu serveur (les cookies sont transmis via useFetch).
export async function useCurrentUser() {
  const { data: session } = await authClient.useSession(useFetch)
  const user = computed(() => session.value?.user ?? null)
  return { user }
}

// Renvoie true si la redirection vers Google a démarré, false si le serveur a refusé (ex. captcha).
export async function signInWithGoogle(callbackURL: string, captchaToken: string) {
  const { error } = await authClient.signIn.social({
    provider: 'google',
    callbackURL,
    fetchOptions: { headers: { 'x-captcha-response': captchaToken } },
  })
  return !error
}

export async function signOut() {
  await authClient.signOut()
  await navigateTo('/', { replace: true, external: true })
}
