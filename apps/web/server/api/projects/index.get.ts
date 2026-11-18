import { desc, eq } from 'drizzle-orm'
import { jobs, projects } from '../../db/schema'

// Liste des projets de l'utilisateur, avec le statut du dernier job.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const rows = await useDb().query.projects.findMany({
    where: eq(projects.userId, user.id),
    orderBy: desc(projects.createdAt),
    columns: { id: true, name: true, createdAt: true },
    with: {
      jobs: {
        orderBy: desc(jobs.createdAt),
        limit: 1,
        columns: { id: true, type: true, status: true, progress: true },
      },
    },
  })
  return rows.map(({ jobs: latest, ...project }) => ({ ...project, latestJob: latest[0] ?? null }))
})
