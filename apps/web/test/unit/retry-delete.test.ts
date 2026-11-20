import { randomUUID } from 'node:crypto'
import { eq } from 'drizzle-orm'
import { afterAll, describe, expect, it } from 'vitest'
import { jobs, projects } from '../../server/db/schema'
import { useDb } from '../../server/utils/db'
import {
  consumePageQuota,
  currentMonth,
  getPageQuota,
  refundPageQuota,
} from '../../server/utils/quota'
import { createTestUser, deleteTestUsers } from './fixtures'
import './setup'

const NOW = new Date('2026-11-20T12:00:00Z')
const MONTH = currentMonth(NOW)

afterAll(deleteTestUsers)

async function createProjectWithFailedJob(userId: string) {
  const projectId = randomUUID()
  const imageKey = `users/${userId}/projects/${projectId}/source.png`
  const db = useDb()
  await db.insert(projects).values({ id: projectId, userId, name: 'Test retry', imageKey })
  const [job] = await db
    .insert(jobs)
    .values({
      projectId,
      userId,
      type: 'detection',
      imageKey,
      status: 'failed',
      error: 'internal_error',
      finishedAt: NOW,
    })
    .returning()
  return { projectId, imageKey, job: job! }
}

describe('retry : remboursement puis reconsommation du quota', () => {
  it('rembourse le quota du job echoue', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW, 1)
    const before = await getPageQuota(useDb(), userId, NOW)
    expect(before.used).toBe(1)

    await refundPageQuota(useDb(), userId, MONTH, 1)
    const after = await getPageQuota(useDb(), userId, NOW)
    expect(after.used).toBe(0)
  })

  it('rembourse plusieurs pages (mode composants)', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW, 5)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(5)

    await refundPageQuota(useDb(), userId, MONTH, 5)
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(0)
  })
})

describe('suppression projet echoue : nettoyage en base', () => {
  it('supprime le projet et ses jobs en cascade', async () => {
    const userId = await createTestUser()
    const { projectId } = await createProjectWithFailedJob(userId)
    const db = useDb()

    await db.delete(projects).where(eq(projects.id, projectId))

    const remaining = await db.query.jobs.findMany({
      where: eq(jobs.projectId, projectId),
    })
    expect(remaining).toHaveLength(0)

    const project = await db.query.projects.findFirst({
      where: eq(projects.id, projectId),
    })
    expect(project).toBeUndefined()
  })

  it('rembourse le quota si aucun job reussi', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW, 1)
    const { projectId } = await createProjectWithFailedJob(userId)
    const db = useDb()

    const projectJobs = await db.query.jobs.findMany({
      where: eq(jobs.projectId, projectId),
      columns: { status: true, createdAt: true },
    })
    const anySucceeded = projectJobs.some((j) => j.status === 'succeeded')
    expect(anySucceeded).toBe(false)

    await db.transaction(async (tx) => {
      await refundPageQuota(tx, userId, MONTH, 1)
      await tx.delete(projects).where(eq(projects.id, projectId))
    })

    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(0)
  })

  it('ne rembourse pas si un job a reussi', async () => {
    const userId = await createTestUser()
    await consumePageQuota(useDb(), userId, NOW, 1)
    const projectId = randomUUID()
    const imageKey = `users/${userId}/projects/${projectId}/source.png`
    const db = useDb()
    await db.insert(projects).values({ id: projectId, userId, name: 'Success', imageKey })
    await db.insert(jobs).values({
      projectId,
      userId,
      type: 'detection',
      imageKey,
      status: 'succeeded',
      finishedAt: NOW,
    })

    const projectJobs = await db.query.jobs.findMany({
      where: eq(jobs.projectId, projectId),
      columns: { status: true },
    })
    const anySucceeded = projectJobs.some((j) => j.status === 'succeeded')
    expect(anySucceeded).toBe(true)

    await db.delete(projects).where(eq(projects.id, projectId))
    expect((await getPageQuota(useDb(), userId, NOW)).used).toBe(1)
  })
})
