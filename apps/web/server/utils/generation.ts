import { and, eq, gte } from 'drizzle-orm'
import { jobs, projects } from '../db/schema'

const logger = useLogger('generation')

type JobRow = typeof jobs.$inferSelect

// Parcours automatique (SPEC § 4) : dès qu'une détection réussit, la génération du code démarre.
// L'IR est écrite sur S3, dans le dossier du projet, puis le job est transmis au worker.
// Aucune page de quota en plus : la page a été comptée à l'import.
export async function launchGeneration(detection: JobRow): Promise<string | null> {
  if (detection.type !== 'detection' || detection.status !== 'succeeded') return null
  if (!detection.ir?.sections.length) return null

  const db = useDb()
  const existing = await db.query.jobs.findFirst({
    where: and(
      eq(jobs.projectId, detection.projectId),
      eq(jobs.type, 'generation'),
      gte(jobs.createdAt, detection.createdAt),
    ),
    columns: { id: true },
  })
  if (existing) return existing.id

  const [job] = await db
    .insert(jobs)
    .values({
      projectId: detection.projectId,
      userId: detection.userId,
      type: 'generation',
      imageKey: detection.imageKey,
    })
    .returning({ id: jobs.id })
  if (!job) return null

  const project = await db.query.projects.findFirst({
    where: eq(projects.id, detection.projectId),
    columns: { mode: true },
  })
  // Mode composants : la génération recadre les sections dans l'image assemblée.
  const imageKey =
    project?.mode === 'components'
      ? compositeKeyOf(detection.userId, detection.projectId)
      : detection.imageKey
  const irKey = `${projectDirOf(detection.imageKey)}/jobs/${job.id}/input-ir.json`
  try {
    await writeTextObject(irKey, JSON.stringify(detection.ir), 'application/json')
    await dispatchJobToWorker({
      jobId: job.id,
      jobType: 'generation',
      imageKey,
      irKey,
      callbackUrl: jobCallbackUrl(),
    })
  } catch (error) {
    logger.error('generation dispatch failed', { jobId: job.id, error })
    await db
      .update(jobs)
      .set({ status: 'failed', error: 'worker_unavailable', finishedAt: new Date() })
      .where(eq(jobs.id, job.id))
    return job.id
  }
  logger.info('generation dispatched', { jobId: job.id, detectionJobId: detection.id })
  return job.id
}
