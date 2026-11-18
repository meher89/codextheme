import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import {
  BASE_URL,
  PNG,
  TEST_CAPTCHA,
  api,
  assertStackIsRunning,
  cleanup,
  createProject,
  createUser,
  db,
  putImage,
  type TestUser,
} from './helpers'

let alice: TestUser
let bob: TestUser

beforeAll(async () => {
  await assertStackIsRunning()
  alice = await createUser()
  bob = await createUser()
})
afterAll(cleanup)

describe('import d’une image', () => {
  it('refuse une page sans session', async () => {
    const response = await fetch(`${BASE_URL}/api/projects`)
    expect(response.status).toBe(401)
  })

  it('refuse un fichier de plus de 10 Mo dès la création', async () => {
    const response = await api(alice, '/api/projects', {
      method: 'POST',
      body: JSON.stringify({ name: 'Lourd', contentType: 'image/png', size: 20 * 1024 * 1024 }),
    })
    expect(response.status).toBe(400)
  })

  it('range l’image chez son propriétaire et enregistre le consentement', async () => {
    const { projectId, upload } = await createProject(alice)
    expect(upload.url).toContain(`/users/${alice.id}/projects/${projectId}/`)
    const consent = await db.query('SELECT granted FROM consents WHERE project_id = $1', [
      projectId,
    ])
    expect(consent.rows[0]?.granted).toBe(true)
  })

  it('fait refuser par le stockage une taille ou un type différents de ceux signés', async () => {
    const { upload } = await createProject(alice)
    expect((await putImage(upload.url, Buffer.concat([PNG, Buffer.alloc(10)]))).ok).toBe(false)
    expect((await putImage(upload.url, PNG, 'image/jpeg')).ok).toBe(false)
    expect((await putImage(upload.url, PNG)).status).toBe(200)
  })

  it('isole les projets et les jobs entre utilisateurs', async () => {
    const { projectId, upload } = await createProject(alice)
    await putImage(upload.url, PNG)

    expect((await api(bob, `/api/projects/${projectId}`)).status).toBe(404)
    const launch = await api(bob, `/api/projects/${projectId}/jobs`, {
      method: 'POST',
      headers: { 'x-captcha-response': TEST_CAPTCHA },
    })
    expect(launch.status).toBe(404)
  })

  it('exige le captcha pour lancer l’analyse', async () => {
    const { projectId, upload } = await createProject(alice)
    await putImage(upload.url, PNG)
    const response = await api(alice, `/api/projects/${projectId}/jobs`, { method: 'POST' })
    expect(response.status).toBe(400)
  })

  it('renvoie 404 pour un identifiant mal formé', async () => {
    expect((await api(alice, '/api/projects/pas-un-uuid')).status).toBe(404)
  })
})
