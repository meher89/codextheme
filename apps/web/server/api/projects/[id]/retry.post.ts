import { eq, inArray } from 'drizzle-orm'
import { jobs, processedCallbacks } from '../../../db/schema'

const logger = useLogger('retry')

// Relance la détection d'un projet dont tous les jobs ont échoué.
// Rembourse le quota consommé par les anciens jobs, supprime leur trace en base, puis relance
// exactement le même processus que jobs.post.ts (quota + dispatch).
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)

  const project = await requireOwnedProject(user.id, projectId)
  const db = useDb()

  const projectJobs = await db.query.jobs.findMany({
    where: eq(jobs.projectId, projectId),
    columns: { id: true, status: true, type: true, createdAt: true },
  })
  const hasActiveJob = projectJobs.some((j) => j.status === 'queued' || j.status === 'running')
  if (hasActiveJob) {
    throw createError({ statusCode: 409, statusMessage: 'Un traitement est déjà en cours' })
  }
  const hasSucceeded = projectJobs.some((j) => j.status === 'succeeded')
  if (hasSucceeded) {
    throw createError({ statusCode: 409, statusMessage: 'Ce projet a déjà un résultat' })
  }
  if (projectJobs.length === 0) {
    throw createError({ statusCode: 400, statusMessage: 'Aucun job à réessayer' })
  }

  const images = project.mode === 'components' ? await listProjectImages(projectId) : []
  const imageKeys =
    project.mode === 'components' ? images.map((i) => i.imageKey) : [project.imageKey]
  if (!imageKeys.length || imageKeys.some((key) => !key || !isKeyOwnedBy(key, user.id))) {
    throw createError({ statusCode: 400, statusMessage: 'Image manquante' })
  }
  const keys = imageKeys as string[]
  const pages = keys.length

  let manifestKey: string | undefined
  if (project.mode === 'components') {
    manifestKey = manifestKeyOf(user.id, projectId)
    await writeTextObject(manifestKey, JSON.stringify(buildManifest(images)), 'application/json')
  }

  const now = new Date()
  const imageKey = keys[0] as string

  const oldJobIds = projectJobs.map((j) => j.id)
  const job = await db.transaction(async (tx) => {
    if (oldJobIds.length > 0) {
      await tx
        .delete(processedCallbacks)
        .where(inArray(processedCallbacks.jobId, oldJobIds))
      await tx.delete(jobs).where(inArray(jobs.id, oldJobIds))
    }
    if (!(await consumePageQuota(tx, user.id, now, pages))) {
      throw createError({ statusCode: 429, statusMessage: 'Quota mensuel atteint' })
    }
    const [created] = await tx
      .insert(jobs)
      .values({ projectId, userId: user.id, type: 'detection', imageKey })
      .returning({ id: jobs.id })
    if (!created) {
      throw createError({ statusCode: 500, statusMessage: 'Création du job impossible' })
    }
    return created
  })

  try {
    await dispatchJobToWorker({
      jobId: job.id,
      jobType: 'detection',
      imageKey,
      ...(manifestKey && { manifestKey }),
      callbackUrl: jobCallbackUrl(),
    })
  } catch (error) {
    logger.error('worker dispatch failed on retry', { jobId: job.id, error })
    await db.transaction(async (tx) => {
      await tx
        .update(jobs)
        .set({ status: 'failed', error: 'worker_unavailable', finishedAt: new Date() })
        .where(eq(jobs.id, job.id))
      await refundPageQuota(tx, user.id, currentMonth(now), pages)
    })
    throw createError({ statusCode: 503, statusMessage: 'Service d\'analyse indisponible' })
  }

  logger.info('job retried', { jobId: job.id, projectId, userId: user.id, pages })
  setResponseStatus(event, 201)
  return { jobId: job.id }
})
