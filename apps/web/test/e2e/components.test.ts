import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import {
  BASE_URL,
  PNG,
  TEST_CAPTCHA,
  api,
  assertStackIsRunning,
  cleanup,
  createUser,
  putImage,
  type TestUser,
} from './helpers'

interface ProjectView {
  mode: string
  imageUrl: string | null
  detection: { ir: { sections: { name: string; source: string }[] } } | null
  jobs: { type: string; status: string }[]
}

let user: TestUser
let projectId: string

async function waitForGeneration(): Promise<ProjectView> {
  for (let attempt = 0; attempt < 60; attempt++) {
    const project = (await (await api(user, `/api/projects/${projectId}`)).json()) as ProjectView
    const generation = project.jobs.find((job) => job.type === 'generation')
    const detection = project.jobs.find((job) => job.type === 'detection')
    if (
      detection?.status === 'failed' ||
      ['succeeded', 'failed'].includes(generation?.status ?? '')
    ) {
      return project
    }
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  throw new Error('la génération ne s’est pas terminée à temps')
}

beforeAll(async () => {
  await assertStackIsRunning()
  user = await createUser()
})
afterAll(cleanup)

describe('mode composants séparés', () => {
  it('importe une image par composant, consomme 1 page par image et livre le ZIP', async () => {
    const image = { contentType: 'image/png', size: PNG.length }
    const response = await api(user, '/api/projects', {
      method: 'POST',
      body: JSON.stringify({
        mode: 'components',
        name: 'Boutique composants',
        retentionConsent: false,
        images: [
          { ...image, kind: 'header', name: 'header' },
          { ...image, kind: 'carousel', name: 'carousel' },
          { ...image, kind: 'other', name: 'bloc-avis' },
        ],
      }),
    })
    expect(response.status).toBe(201)
    const created = (await response.json()) as { projectId: string; uploads: { url: string }[] }
    projectId = created.projectId
    expect(created.uploads).toHaveLength(3)
    for (const upload of created.uploads) expect((await putImage(upload.url, PNG)).status).toBe(200)

    const launch = await api(user, `/api/projects/${projectId}/jobs`, {
      method: 'POST',
      headers: { 'x-captcha-response': TEST_CAPTCHA },
    })
    expect(launch.status).toBe(201)

    const project = await waitForGeneration()
    expect(project.mode).toBe('components')
    expect(project.jobs.find((job) => job.type === 'generation')?.status).toBe('succeeded')
    expect(project.detection?.ir.sections.map((s) => s.name)).toEqual([
      'header',
      'carousel',
      'bloc-avis',
    ])
    expect(project.detection?.ir.sections.every((s) => s.source === 'user')).toBe(true)
    expect(project.imageUrl).toContain('composite.png')

    const quota = (await (await api(user, '/api/me/quota')).json()) as { used: number }
    expect(quota.used).toBe(3)

    const redirect = await api(user, `/api/projects/${projectId}/export`, { redirect: 'manual' })
    const zip = Buffer.from(
      await (await fetch(redirect.headers.get('location') ?? '')).arrayBuffer(),
    )
    for (const path of [
      'site/components/header.html',
      'site/components/carousel.html',
      'site/components/bloc-avis.html',
    ]) {
      expect(zip.includes(path)).toBe(true)
    }
  })

  it('refuse plus de 12 composants ou deux noms identiques', async () => {
    const image = { contentType: 'image/png', size: PNG.length, kind: 'other' }
    const tooMany = Array.from({ length: 13 }, (_, i) => ({ ...image, name: `bloc-${i}` }))
    for (const images of [
      tooMany,
      [
        { ...image, name: 'a' },
        { ...image, name: 'a' },
      ],
    ]) {
      const response = await fetch(`${BASE_URL}/api/projects`, {
        method: 'POST',
        headers: { cookie: user.cookie, 'content-type': 'application/json' },
        body: JSON.stringify({ mode: 'components', name: 'X', retentionConsent: false, images }),
      })
      expect(response.status).toBe(400)
    }
  })
})
