import { eq } from 'drizzle-orm'
import { jobs, projects } from '../../../db/schema'

const logger = useLogger('delete-project')

// Supprime un projet et tous ses fichiers S3. Si aucun job n'a réussi, le quota est remboursé.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)
  const project = await requireOwnedProject(user.id, projectId)
  const db = useDb()

  const hasActiveJob = await db.query.jobs.findFirst({
    where: eq(jobs.projectId, projectId),
    columns: { id: true, status: true },
  })
  if (hasActiveJob && (hasActiveJob.status === 'queued' || hasActiveJob.status === 'running')) {
    throw createError({
      statusCode: 409,
      statusMessage: 'Impossible de supprimer un projet en cours de traitement',
    })
  }

  const projectJobs = await db.query.jobs.findMany({
    where: eq(jobs.projectId, projectId),
    columns: { status: true, createdAt: true },
  })
  const anySucceeded = projectJobs.some((j) => j.status === 'succeeded')

  const images = project.mode === 'components' ? await listProjectImages(projectId) : []
  const pages = project.mode === 'components' ? images.length : 1

  await db.transaction(async (tx) => {
    if (!anySucceeded && projectJobs.length > 0) {
      const month = currentMonth(projectJobs[0]!.createdAt)
      await refundPageQuota(tx, user.id, month, pages)
    }
    await tx.delete(projects).where(eq(projects.id, projectId))
  })

  const prefix = `users/${user.id}/projects/${projectId}/`
  const deleted = await deletePrefix(prefix)
  logger.info('project deleted', { projectId, userId: user.id, s3Deleted: deleted, refunded: !anySucceeded })

  return { deleted: true }
})
