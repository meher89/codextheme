// Protège une page : sans session, redirection vers /login (puis retour à la page demandée).
// Utilisation dans une page : definePageMeta({ middleware: 'auth' })
export default defineNuxtRouteMiddleware(async (to) => {
  const { user } = await useCurrentUser()
  if (!user.value) {
    return navigateTo({ path: '/login', query: { redirect: to.fullPath } })
  }
})
