import { and, desc, eq } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

// Accents (diacritiques) séparés de leur lettre par normalize('NFD').
const DIACRITICS = /[̀-ͯ]/g

// Téléchargement du ZIP : redirige vers une URL signée toute neuve (valable 5 minutes).
// Le lien de la page reste donc valide même si l'utilisateur clique longtemps après.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const project = await requireOwnedProject(user.id, getIdParam(event))
  const generation = await useDb().query.jobs.findFirst({
    where: and(
      eq(jobs.projectId, project.id),
      eq(jobs.type, 'generation'),
      eq(jobs.status, 'succeeded'),
    ),
    orderBy: desc(jobs.createdAt),
    columns: { zipKey: true },
  })
  const zipKey = generation?.zipKey
  if (!zipKey || !isKeyOwnedBy(zipKey, user.id)) {
    throw createError({ statusCode: 404, statusMessage: 'Not Found' })
  }
  return sendRedirect(event, await createDownloadUrl(zipKey, `${slugify(project.name)}.zip`), 302)
})

// Nom de fichier sûr : lettres, chiffres et tirets uniquement.
function slugify(name: string): string {
  const slug = name
    .normalize('NFD')
    .replace(DIACRITICS, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return slug.slice(0, 60) || 'site'
}
