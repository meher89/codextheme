import { authClient } from '~/lib/auth-client'

// Session de l'utilisateur, compatible avec le rendu serveur (les cookies sont transmis via useFetch).
export async function useCurrentUser() {
  const { data: session } = await authClient.useSession(useFetch)
  const user = computed(() => session.value?.user ?? null)
  return { user }
}

export async function signInWithGoogle(callbackURL: string) {
  await authClient.signIn.social({ provider: 'google', callbackURL })
}

export async function signOut() {
  await authClient.signOut()
  await navigateTo('/', { replace: true, external: true })
}
