import { irDocumentSchema, type JobCallback } from '@codextheme/schema'
import { and, eq, inArray, sql } from 'drizzle-orm'
import type { PgUpdateSetSource } from 'drizzle-orm/pg-core'
import { jobs, processedCallbacks } from '../db/schema'

const MAX_IR_BYTES = 2 * 1024 * 1024
const ACTIVE_STATUSES = ['queued', 'running'] as const

type JobRow = typeof jobs.$inferSelect
// Valeurs simples ou expressions SQL (ex. GREATEST) pour la mise à jour d'un job.
type JobUpdate = PgUpdateSetSource<typeof jobs>

export type CallbackOutcome = 'applied' | 'duplicate'

// Le résultat doit se trouver dans le dossier du job, chez le bon utilisateur.
export function isExpectedResultKey(job: JobRow, resultKey: string): boolean {
  const projectDir = job.imageKey.slice(0, job.imageKey.lastIndexOf('/'))
  return (
    isKeyOwnedBy(resultKey, job.userId) && resultKey.startsWith(`${projectDir}/jobs/${job.id}/`)
  )
}

// Traduit un événement du worker en modification du job.
async function buildUpdate(job: JobRow, callback: JobCallback): Promise<JobUpdate> {
  if (callback.event === 'progress') {
    return {
      status: 'running',
      step: callback.step ?? null,
      // Les callbacks peuvent arriver dans le désordre : la progression ne recule jamais.
      progress: sql`GREATEST(${jobs.progress}, ${callback.progress ?? 0})`,
      startedAt: sql`COALESCE(${jobs.startedAt}, now())`,
    }
  }

  const finished: JobUpdate = { finishedAt: new Date(), step: null, ...usageColumns(callback) }
  if (callback.event === 'failed') {
    return { ...finished, status: 'failed', error: callback.error?.code ?? 'internal_error' }
  }
  return {
    ...finished,
    status: 'succeeded',
    progress: 100,
    ...(await resultColumns(job, callback)),
  }
}

function usageColumns(callback: JobCallback): JobUpdate {
  return {
    promptVersion: callback.promptVersion ?? null,
    ...(callback.usage && {
      inputTokens: callback.usage.inputTokens,
      outputTokens: callback.usage.outputTokens,
      costUsd: callback.usage.costUsd.toFixed(4),
    }),
  }
}

// L'IR est relue depuis S3 et revalidée : on ne fait jamais confiance à une sortie non vérifiée.
async function resultColumns(job: JobRow, callback: JobCallback): Promise<JobUpdate> {
  const resultKey = callback.resultKey
  if (!resultKey || !isExpectedResultKey(job, resultKey)) {
    return { status: 'failed', error: 'internal_error' }
  }
  if (job.type === 'generation') return { zipKey: resultKey }

  const parsed = irDocumentSchema.safeParse(
    parseJson(await readTextObject(resultKey, MAX_IR_BYTES)),
  )
  if (!parsed.success) return { status: 'failed', error: 'ai_invalid_output' }
  return { ir: parsed.data, irVersion: parsed.data.irVersion }
}

export function parseJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return undefined
  }
}

// Applique un callback une seule fois : le couple (jobId, eventKey) et le nonce sont uniques.
// Un doublon (relance du worker, rejeu) est reconnu et ignoré sans erreur.
export async function applyJobCallback(
  job: JobRow,
  callback: JobCallback,
  nonce: string,
): Promise<CallbackOutcome> {
  const update = await buildUpdate(job, callback)
  return useDb().transaction(async (tx) => {
    const recorded = await tx
      .insert(processedCallbacks)
      .values({ nonce, jobId: job.id, eventKey: callback.eventKey })
      .onConflictDoNothing()
      .returning({ nonce: processedCallbacks.nonce })
    if (recorded.length === 0) return 'duplicate'

    await tx
      .update(jobs)
      .set(update)
      .where(and(eq(jobs.id, job.id), inArray(jobs.status, ACTIVE_STATUSES)))
    return 'applied'
  })
}
