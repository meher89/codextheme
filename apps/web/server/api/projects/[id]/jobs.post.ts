import { and, eq, ne } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

const logger = useLogger('jobs')

// Étape 2 de l'import : confirme que les images sont bien arrivées, consomme le quota
// (mode page : 1 page, mode composants : 1 page par image), crée le job de détection et le
// transmet au worker. Protégé par Turnstile.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)
  await requireTurnstile(event)

  const project = await requireOwnedProject(user.id, projectId)
  const db = useDb()
  const activeJob = await db.query.jobs.findFirst({
    where: and(
      eq(jobs.projectId, projectId),
      eq(jobs.type, 'detection'),
      ne(jobs.status, 'failed'),
    ),
  })
  if (activeJob) throw createError({ statusCode: 409, statusMessage: 'Analyse déjà lancée' })

  const images = project.mode === 'components' ? await listProjectImages(projectId) : []
  const imageKeys =
    project.mode === 'components' ? images.map((i) => i.imageKey) : [project.imageKey]
  if (!imageKeys.length || imageKeys.some((key) => !key || !isKeyOwnedBy(key, user.id))) {
    throw createError({ statusCode: 400, statusMessage: 'Image manquante' })
  }
  const keys = imageKeys as string[]
  await Promise.all(keys.map(assertUploadedImageIsValid))

  let manifestKey: string | undefined
  if (project.mode === 'components') {
    manifestKey = manifestKeyOf(user.id, projectId)
    await writeTextObject(manifestKey, JSON.stringify(buildManifest(images)), 'application/json')
  }

  const now = new Date()
  const pages = keys.length
  const imageKey = keys[0] as string
  const job = await db.transaction(async (tx) => {
    if (!(await consumePageQuota(tx, user.id, now, pages))) {
      throw createError({ statusCode: 429, statusMessage: 'Quota mensuel atteint' })
    }
    const [created] = await tx
      .insert(jobs)
      .values({ projectId, userId: user.id, type: 'detection', imageKey })
      .returning({ id: jobs.id })
    if (!created)
      throw createError({ statusCode: 500, statusMessage: 'Création du job impossible' })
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
    logger.error('worker dispatch failed', { jobId: job.id, error })
    await db.transaction(async (tx) => {
      await tx
        .update(jobs)
        .set({ status: 'failed', error: 'worker_unavailable', finishedAt: new Date() })
        .where(eq(jobs.id, job.id))
      await refundPageQuota(tx, user.id, currentMonth(now), pages)
    })
    throw createError({ statusCode: 503, statusMessage: 'Service d’analyse indisponible' })
  }

  logger.info('job dispatched', { jobId: job.id, projectId, userId: user.id, pages })
  setResponseStatus(event, 201)
  return { jobId: job.id }
})

// La taille et le type réels sont vérifiés côté stockage : un fichier non conforme est supprimé.
async function assertUploadedImageIsValid(imageKey: string): Promise<void> {
  const stored = await headObject(imageKey)
  if (!stored) throw createError({ statusCode: 400, statusMessage: 'Image non reçue' })

  const typeAllowed = imageContentTypes.some((type) => type === stored.contentType)
  if (stored.size > MAX_UPLOAD_BYTES || !typeAllowed) {
    await deleteObject(imageKey)
    throw createError({ statusCode: 400, statusMessage: 'Image non conforme' })
  }
}
