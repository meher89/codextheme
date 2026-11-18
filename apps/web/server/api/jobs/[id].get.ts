import { and, eq } from 'drizzle-orm'
import { jobs } from '../../db/schema'

// Statut d'un job, interrogé par le navigateur toutes les 2 secondes (polling).
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const job = await useDb().query.jobs.findFirst({
    where: and(eq(jobs.id, getIdParam(event)), eq(jobs.userId, user.id)),
    columns: {
      id: true,
      projectId: true,
      type: true,
      status: true,
      progress: true,
      step: true,
      error: true,
      createdAt: true,
      finishedAt: true,
    },
  })
  if (!job) throw createError({ statusCode: 404, statusMessage: 'Not Found' })
  return job
})
