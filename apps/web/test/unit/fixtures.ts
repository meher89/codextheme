import { randomUUID } from 'node:crypto'
import { inArray } from 'drizzle-orm'
import { user } from '../../server/db/auth-schema'
import { jobs, projects } from '../../server/db/schema'
import { useDb } from '../../server/utils/db'

type JobType = (typeof jobs.$inferInsert)['type']
export type JobRow = typeof jobs.$inferSelect

// Utilisateurs créés pendant un fichier de test, supprimés à la fin (cascade sur le reste).
const createdUserIds: string[] = []

export async function createTestUser(): Promise<string> {
  const id = `test-${randomUUID()}`
  await useDb()
    .insert(user)
    .values({ id, name: 'Test', email: `${id}@example.invalid`, emailVerified: true })
  createdUserIds.push(id)
  return id
}

export async function createTestJob(type: JobType = 'detection'): Promise<JobRow> {
  const userId = await createTestUser()
  const projectId = randomUUID()
  const imageKey = `users/${userId}/projects/${projectId}/source.png`
  const db = useDb()
  await db.insert(projects).values({ id: projectId, userId, name: 'Projet test', imageKey })
  const [job] = await db.insert(jobs).values({ projectId, userId, type, imageKey }).returning()
  if (!job) throw new Error('job non créé')
  return job
}

export async function reloadJob(id: string): Promise<JobRow> {
  const job = await useDb().query.jobs.findFirst({ where: (table, { eq }) => eq(table.id, id) })
  if (!job) throw new Error('job introuvable')
  return job
}

export async function deleteTestUsers(): Promise<void> {
  if (createdUserIds.length === 0) return
  await useDb()
    .delete(user)
    .where(inArray(user.id, createdUserIds.splice(0)))
}
