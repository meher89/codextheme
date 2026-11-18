import { desc } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

// Détail d'un projet de l'utilisateur et historique de ses jobs.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const project = await requireOwnedProject(user.id, getIdParam(event))
  const projectJobs = await useDb().query.jobs.findMany({
    where: (job, { eq }) => eq(job.projectId, project.id),
    orderBy: desc(jobs.createdAt),
    columns: { id: true, type: true, status: true, progress: true, createdAt: true },
  })
  return {
    id: project.id,
    name: project.name,
    retentionConsent: project.retentionConsent,
    createdAt: project.createdAt,
    jobs: projectJobs,
  }
})
