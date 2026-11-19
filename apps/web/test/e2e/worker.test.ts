import { randomUUID } from 'node:crypto'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import {
  PNG,
  TEST_CAPTCHA,
  WORKER_URL,
  api,
  assertStackIsRunning,
  cleanup,
  createProject,
  createUser,
  db,
  putImage,
  sendCallback,
  type TestUser,
} from './helpers'

interface JobStatus {
  status: string
  progress: number
  error: string | null
}

let user: TestUser
let jobId: string
let projectId: string

async function waitForEnd(id: string): Promise<JobStatus> {
  for (let attempt = 0; attempt < 40; attempt++) {
    const job = (await (await api(user, `/api/jobs/${id}`)).json()) as JobStatus
    if (job.status === 'succeeded' || job.status === 'failed') return job
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  throw new Error('le job ne s’est pas terminé à temps')
}

beforeAll(async () => {
  await assertStackIsRunning()
  user = await createUser()
  const created = await createProject(user)
  projectId = created.projectId
  const upload = created.upload
  await putImage(upload.url, PNG)
  const response = await api(user, `/api/projects/${projectId}/jobs`, {
    method: 'POST',
    headers: { 'x-captcha-response': TEST_CAPTCHA },
  })
  expect(response.status).toBe(201)
  jobId = ((await response.json()) as { jobId: string }).jobId
})
afterAll(cleanup)

describe('analyse par le worker', () => {
  it('termine le job et enregistre une IR valide', async () => {
    expect(await waitForEnd(jobId)).toMatchObject({ status: 'succeeded', progress: 100 })
    const { rows } = await db.query('SELECT ir, started_at FROM jobs WHERE id = $1', [jobId])
    expect(rows[0].ir.irVersion).toBe('0.1.0')
    expect(rows[0].started_at).not.toBeNull()
  })

  it('renvoie au client les sections détectées et une URL d’image temporaire', async () => {
    const response = await api(user, `/api/projects/${projectId}`)
    const project = (await response.json()) as {
      imageUrl: string | null
      detection: { jobId: string; ir: { sections: unknown[] } } | null
    }
    expect(project.detection?.jobId).toBe(jobId)
    expect(Array.isArray(project.detection?.ir.sections)).toBe(true)
    expect(project.imageUrl).toContain('X-Amz-Signature=')

    const image = await fetch(project.imageUrl ?? '')
    expect(image.status).toBe(200)
    expect(image.headers.get('content-type')).toBe('image/png')
  })

  it('reçoit chaque étape une seule fois', async () => {
    const { rows } = await db.query(
      'SELECT event_key FROM processed_callbacks WHERE job_id = $1 ORDER BY received_at',
      [jobId],
    )
    expect(rows.map((row) => row.event_key)).toEqual([
      'progress:download',
      'progress:validate',
      'progress:analyze',
      'progress:save',
      'succeeded',
    ])
  })

  it('décompte la page du quota', async () => {
    const quota = (await (await api(user, '/api/me/quota')).json()) as { used: number }
    expect(quota.used).toBe(1)
  })

  it('refuse une demande non signée côté worker', async () => {
    const response = await fetch(`${WORKER_URL}/jobs`, { method: 'POST', body: '{}' })
    expect(response.status).toBe(401)
  })
})

describe('callback interne', () => {
  const progress = () =>
    JSON.stringify({ jobId, event: 'progress', eventKey: 'progress:extra', progress: 10 })

  it('ignore un doublon et ne modifie pas un job terminé', async () => {
    const late = JSON.stringify({ jobId, event: 'succeeded', eventKey: 'succeeded' })
    expect(await (await sendCallback(late)).json()).toEqual({ outcome: 'duplicate' })
    const { rows } = await db.query('SELECT status FROM jobs WHERE id = $1', [jobId])
    expect(rows[0].status).toBe('succeeded')
  })

  it('ignore le rejeu d’un message (même nonce)', async () => {
    const nonce = randomUUID()
    await sendCallback(progress(), { nonce })
    expect(await (await sendCallback(progress(), { nonce })).json()).toEqual({
      outcome: 'duplicate',
    })
  })

  it.each([
    ['une mauvaise signature', { secret: 'mauvais-secret-0123456789-0123456789' }],
    ['une signature expirée', { timestamp: String(Math.floor(Date.now() / 1000) - 600) }],
  ])('refuse %s (401)', async (_label, options) => {
    expect((await sendCallback(progress(), options)).status).toBe(401)
  })

  it('refuse un message mal formé (400) ou un job inconnu (404)', async () => {
    expect((await sendCallback(JSON.stringify({ jobId, event: 'progress' }))).status).toBe(400)
    const unknown = JSON.stringify({
      jobId: randomUUID(),
      event: 'progress',
      eventKey: 'progress:x',
    })
    expect((await sendCallback(unknown)).status).toBe(404)
  })
})
