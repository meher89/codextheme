import type { IrDocument, JobRequest } from '@codextheme/schema'
import { eq } from 'drizzle-orm'
import { afterAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { jobs } from '../../server/db/schema'
import { useDb } from '../../server/utils/db'
import { launchGeneration } from '../../server/utils/generation'
import { createTestJob, deleteTestUsers, reloadJob, type JobRow } from './fixtures'

const writeTextObject = vi.fn<(key: string, body: string, contentType: string) => Promise<void>>()
const dispatchJobToWorker = vi.fn<(request: JobRequest) => Promise<void>>()
vi.stubGlobal('writeTextObject', writeTextObject)
vi.stubGlobal('dispatchJobToWorker', dispatchJobToWorker)
vi.stubGlobal('jobCallbackUrl', () => 'http://web.test/api/internal/jobs/callback')

const IR: IrDocument = {
  irVersion: '0.1.0',
  image: { width: 800, height: 600, originalWidth: 800, originalHeight: 600 },
  designTokens: { colors: [], fonts: [], fontSizes: [], spacings: [], radii: [] },
  sections: [
    {
      id: '1-header',
      name: 'header',
      category: 'header',
      bbox: { x: 0, y: 0, width: 800, height: 100 },
      confidence: 0.9,
      source: 'ai',
      children: [],
    },
  ],
}

afterAll(deleteTestUsers)
beforeEach(() => {
  writeTextObject.mockReset().mockResolvedValue()
  dispatchJobToWorker.mockReset().mockResolvedValue()
})

async function succeededDetection(ir: IrDocument = IR): Promise<JobRow> {
  const job = await createTestJob('detection')
  await useDb().update(jobs).set({ status: 'succeeded', ir }).where(eq(jobs.id, job.id))
  return reloadJob(job.id)
}

describe('lancement automatique de la génération', () => {
  it('écrit l’IR dans le dossier du projet et transmet le job au worker', async () => {
    const detection = await succeededDetection()
    const generationId = await launchGeneration(detection)

    const projectDir = detection.imageKey.slice(0, detection.imageKey.lastIndexOf('/'))
    const irKey = `${projectDir}/jobs/${generationId}/input-ir.json`
    expect(writeTextObject).toHaveBeenCalledWith(irKey, expect.any(String), 'application/json')
    // PostgreSQL (jsonb) réordonne les clés : on compare le contenu, pas le texte.
    expect(JSON.parse(writeTextObject.mock.calls[0]?.[1] ?? '')).toEqual(IR)
    expect(dispatchJobToWorker).toHaveBeenCalledWith(
      expect.objectContaining({ jobId: generationId, jobType: 'generation', irKey }),
    )
    const generation = await reloadJob(generationId ?? '')
    expect(generation).toMatchObject({
      type: 'generation',
      status: 'queued',
      userId: detection.userId,
    })
  })

  it('ne lance qu’une génération par détection, même si le callback est rejoué', async () => {
    const detection = await succeededDetection()
    const first = await launchGeneration(detection)
    const second = await launchGeneration(detection)
    expect(second).toBe(first)
    expect(dispatchJobToWorker).toHaveBeenCalledTimes(1)
  })

  it('marque la génération en échec si le worker est injoignable', async () => {
    dispatchJobToWorker.mockRejectedValue(new Error('ECONNREFUSED'))
    const generationId = await launchGeneration(await succeededDetection())
    expect(await reloadJob(generationId ?? '')).toMatchObject({
      status: 'failed',
      error: 'worker_unavailable',
    })
  })

  it('ne lance rien sans section détectée ou si la détection a échoué', async () => {
    expect(await launchGeneration(await succeededDetection({ ...IR, sections: [] }))).toBeNull()
    expect(await launchGeneration(await createTestJob('detection'))).toBeNull()
    expect(dispatchJobToWorker).not.toHaveBeenCalled()
  })
})
