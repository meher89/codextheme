import { and, desc, eq } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

// Détail d'un projet de l'utilisateur : historique des jobs, image (URL signée temporaire)
// et résultat de la dernière détection réussie.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const project = await requireOwnedProject(user.id, getIdParam(event))
  const db = useDb()
  const projectJobs = await db.query.jobs.findMany({
    where: eq(jobs.projectId, project.id),
    orderBy: desc(jobs.createdAt),
    columns: { id: true, type: true, status: true, progress: true, createdAt: true },
  })
  const detection = await db.query.jobs.findFirst({
    where: and(
      eq(jobs.projectId, project.id),
      eq(jobs.type, 'detection'),
      eq(jobs.status, 'succeeded'),
    ),
    orderBy: desc(jobs.createdAt),
    columns: { id: true, ir: true, finishedAt: true },
  })
  // Mode composants : l'image assemblée par le worker n'existe qu'après la détection.
  const imageKey =
    project.mode === 'components'
      ? detection
        ? compositeKeyOf(user.id, project.id)
        : null
      : project.imageKey
  const imageUrl =
    imageKey && isKeyOwnedBy(imageKey, user.id) ? await createDownloadUrl(imageKey) : null

  return {
    id: project.id,
    name: project.name,
    mode: project.mode,
    retentionConsent: project.retentionConsent,
    createdAt: project.createdAt,
    jobs: projectJobs,
    imageUrl,
    detection: detection?.ir
      ? { jobId: detection.id, finishedAt: detection.finishedAt, ir: detection.ir }
      : null,
  }
})
