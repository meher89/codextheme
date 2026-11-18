// Quota de pages de l'utilisateur connecté pour le mois en cours.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  return getPageQuota(useDb(), user.id)
})
