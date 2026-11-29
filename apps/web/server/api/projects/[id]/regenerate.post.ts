import { and, eq, inArray, sql } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

const logger = useLogger('regenerate')

// Relance le parcours complet (détection puis génération automatique) en conservant l'historique.
// Comme un nouvel import, cette action consomme le quota correspondant aux images du projet.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)
  await requireTurnstile(event)

  const project = await requireOwnedProject(user.id, projectId)
  const images = project.mode === 'components' ? await listProjectImages(projectId) : []
  const imageKeys =
    project.mode === 'components' ? images.map((image) => image.imageKey) : [project.imageKey]
  if (!imageKeys.length || imageKeys.some((key) => !key || !isKeyOwnedBy(key, user.id))) {
    throw createError({ statusCode: 400, statusMessage: 'Image manquante' })
  }
  const keys = imageKeys as string[]
  await Promise.all(keys.map(assertStoredImageExists))

  let manifestKey: string | undefined
  if (project.mode === 'components') {
    manifestKey = manifestKeyOf(user.id, projectId)
    await writeTextObject(manifestKey, JSON.stringify(buildManifest(images)), 'application/json')
  }

  const db = useDb()
  const now = new Date()
  const pages = keys.length
  const imageKey = keys[0] as string
  const job = await db.transaction(async (tx) => {
    // Sérialise deux clics/requêtes simultanés pour ne créer et facturer qu'un seul job.
    await tx.execute(sql`select pg_advisory_xact_lock(hashtext(${`regenerate:${projectId}`}))`)

    const [activeJob] = await tx
      .select({ id: jobs.id })
      .from(jobs)
      .where(and(eq(jobs.projectId, projectId), inArray(jobs.status, ['queued', 'running'])))
      .limit(1)
    if (activeJob) {
      throw createError({ statusCode: 409, statusMessage: 'Un traitement est déjà en cours' })
    }

    const [successfulJob] = await tx
      .select({ id: jobs.id })
      .from(jobs)
      .where(and(eq(jobs.projectId, projectId), eq(jobs.status, 'succeeded')))
      .limit(1)
    if (!successfulJob) {
      throw createError({ statusCode: 409, statusMessage: 'Aucun résultat à régénérer' })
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
    logger.error('worker dispatch failed on regeneration', { jobId: job.id, error })
    await db.transaction(async (tx) => {
      await tx
        .update(jobs)
        .set({ status: 'failed', error: 'worker_unavailable', finishedAt: new Date() })
        .where(eq(jobs.id, job.id))
      await refundPageQuota(tx, user.id, currentMonth(now), pages)
    })
    throw createError({ statusCode: 503, statusMessage: 'Service d’analyse indisponible' })
  }

  logger.info('project regeneration dispatched', {
    jobId: job.id,
    projectId,
    userId: user.id,
    pages,
  })
  setResponseStatus(event, 201)
  return { jobId: job.id }
})

async function assertStoredImageExists(imageKey: string): Promise<void> {
  if (!(await headObject(imageKey))) {
    throw createError({ statusCode: 400, statusMessage: 'Image introuvable' })
  }
}
