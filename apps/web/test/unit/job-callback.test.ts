import { randomUUID } from 'node:crypto'
import type { JobCallback } from '@codextheme/schema'
import { afterAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { applyJobCallback, isExpectedResultKey } from '../../server/utils/job-callback'
import { createTestJob, deleteTestUsers, reloadJob, type JobRow } from './fixtures'

const readTextObject = vi.fn<(key: string, maxBytes: number) => Promise<string>>()
vi.stubGlobal('readTextObject', readTextObject)

const VALID_IR = {
  irVersion: '0.1.0',
  image: { width: 800, height: 600, originalWidth: 800, originalHeight: 600 },
  designTokens: { colors: [], fonts: [], fontSizes: [], spacings: [], radii: [] },
  sections: [],
}

afterAll(deleteTestUsers)
beforeEach(() => readTextObject.mockReset())

function resultKey(job: JobRow, file: string): string {
  return `${job.imageKey.slice(0, job.imageKey.lastIndexOf('/'))}/jobs/${job.id}/${file}`
}

function progress(job: JobRow, step: string, value: number): JobCallback {
  return { jobId: job.id, event: 'progress', eventKey: `progress:${step}`, step, progress: value }
}

function succeeded(job: JobRow, key: string): JobCallback {
  return {
    jobId: job.id,
    event: 'succeeded',
    eventKey: 'succeeded',
    resultKey: key,
    usage: { inputTokens: 1200, outputTokens: 300, costUsd: 0.0123 },
    promptVersion: 'detect.v1',
  }
}

const apply = (job: JobRow, callback: JobCallback) => applyJobCallback(job, callback, randomUUID())

describe('callback du worker', () => {
  it('passe le job en cours et enregistre la progression', async () => {
    const job = await createTestJob()
    expect(await apply(job, progress(job, 'validate', 20))).toBe('applied')

    const updated = await reloadJob(job.id)
    expect(updated).toMatchObject({ status: 'running', progress: 20, step: 'validate' })
    expect(updated.startedAt).not.toBeNull()
  })

  it('ne fait jamais reculer la progression (callbacks dans le désordre)', async () => {
    const job = await createTestJob()
    await apply(job, progress(job, 'analyze', 50))
    await apply(job, progress(job, 'download', 5))
    expect((await reloadJob(job.id)).progress).toBe(50)
  })

  it('ignore un événement déjà reçu (même jobId et eventKey)', async () => {
    const job = await createTestJob()
    expect(await apply(job, progress(job, 'download', 5))).toBe('applied')
    expect(await apply(job, progress(job, 'download', 5))).toBe('duplicate')
  })

  it('ignore le rejeu d’un nonce déjà utilisé', async () => {
    const job = await createTestJob()
    const nonce = randomUUID()
    await applyJobCallback(job, progress(job, 'download', 5), nonce)
    expect(await applyJobCallback(job, progress(job, 'save', 90), nonce)).toBe('duplicate')
  })

  it('enregistre l’IR validée, l’usage et la version du prompt à la fin de la détection', async () => {
    const job = await createTestJob('detection')
    readTextObject.mockResolvedValue(JSON.stringify(VALID_IR))

    await apply(job, succeeded(job, resultKey(job, 'ir.json')))

    const updated = await reloadJob(job.id)
    expect(updated).toMatchObject({
      status: 'succeeded',
      progress: 100,
      irVersion: '0.1.0',
      inputTokens: 1200,
      outputTokens: 300,
      costUsd: '0.0123',
      promptVersion: 'detect.v1',
      step: null,
    })
    expect(updated.ir).toEqual(VALID_IR)
    expect(updated.finishedAt).not.toBeNull()
  })

  it('met le job en échec si l’IR ne respecte pas le schéma', async () => {
    const job = await createTestJob('detection')
    readTextObject.mockResolvedValue(JSON.stringify({ ...VALID_IR, irVersion: '9.9.9' }))
    await apply(job, succeeded(job, resultKey(job, 'ir.json')))
    expect(await reloadJob(job.id)).toMatchObject({ status: 'failed', error: 'ai_invalid_output' })
  })

  it('met le job en échec si le résultat n’est pas du JSON', async () => {
    const job = await createTestJob('detection')
    readTextObject.mockResolvedValue('pas du json')
    await apply(job, succeeded(job, resultKey(job, 'ir.json')))
    expect((await reloadJob(job.id)).error).toBe('ai_invalid_output')
  })

  it('refuse un résultat rangé hors du dossier du job, sans le lire', async () => {
    const job = await createTestJob('detection')
    await apply(job, succeeded(job, 'users/autre-utilisateur/projects/x/jobs/y/ir.json'))
    expect(await reloadJob(job.id)).toMatchObject({ status: 'failed', error: 'internal_error' })
    expect(readTextObject).not.toHaveBeenCalled()
  })

  it('enregistre la clé du ZIP à la fin de la génération', async () => {
    const job = await createTestJob('generation')
    const key = resultKey(job, 'export.zip')
    await apply(job, succeeded(job, key))
    expect(await reloadJob(job.id)).toMatchObject({ status: 'succeeded', zipKey: key })
  })

  it('enregistre le code d’erreur d’un échec', async () => {
    const job = await createTestJob()
    await apply(job, {
      jobId: job.id,
      event: 'failed',
      eventKey: 'failed',
      error: { code: 'invalid_image', message: 'Image illisible' },
    })
    expect(await reloadJob(job.id)).toMatchObject({ status: 'failed', error: 'invalid_image' })
  })

  it('ne modifie plus un job terminé', async () => {
    const job = await createTestJob('generation')
    await apply(job, succeeded(job, resultKey(job, 'export.zip')))
    await apply(job, progress(job, 'late', 10))
    expect(await reloadJob(job.id)).toMatchObject({ status: 'succeeded', progress: 100 })
  })
})

describe('isExpectedResultKey', () => {
  it('n’accepte que le dossier du job, chez son propriétaire', async () => {
    const job = await createTestJob()
    expect(isExpectedResultKey(job, resultKey(job, 'ir.json'))).toBe(true)
    expect(isExpectedResultKey(job, resultKey(job, 'ir.json').replace(job.id, randomUUID()))).toBe(
      false,
    )
    expect(isExpectedResultKey(job, job.imageKey)).toBe(false)
  })
})
