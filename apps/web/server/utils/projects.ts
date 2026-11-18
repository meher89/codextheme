import { and, count, eq, gt } from 'drizzle-orm'
import type { H3Event } from 'h3'
import { z } from 'zod'
import { projects } from '../db/schema'

// Limite anti-abus : nombre de projets créés par 24 h (un projet sans job ne consomme pas de quota).
const MAX_PROJECTS_PER_DAY = 30

const idParamSchema = z.object({ id: z.uuid() })

// Lit l'identifiant dans l'URL ; un identifiant mal formé donne 404 (et non une erreur SQL).
export function getIdParam(event: H3Event): string {
  const result = idParamSchema.safeParse(event.context.params)
  if (!result.success) throw createError({ statusCode: 404, statusMessage: 'Not Found' })
  return result.data.id
}

// Renvoie le projet s'il appartient à l'utilisateur, sinon 404 (on ne révèle pas son existence).
export async function requireOwnedProject(userId: string, projectId: string) {
  const project = await useDb().query.projects.findFirst({
    where: and(eq(projects.id, projectId), eq(projects.userId, userId)),
  })
  if (!project) throw createError({ statusCode: 404, statusMessage: 'Not Found' })
  return project
}

export async function assertProjectCreationAllowed(userId: string): Promise<void> {
  const since = new Date(Date.now() - 24 * 60 * 60 * 1000)
  const [row] = await useDb()
    .select({ total: count() })
    .from(projects)
    .where(and(eq(projects.userId, userId), gt(projects.createdAt, since)))
  if ((row?.total ?? 0) >= MAX_PROJECTS_PER_DAY) {
    throw createError({ statusCode: 429, statusMessage: 'Too Many Projects' })
  }
}
