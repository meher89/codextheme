import { jobCallbackSchema } from '@codextheme/schema'
import { eq } from 'drizzle-orm'
import { jobs } from '../../../db/schema'

const logger = useLogger('job-callback')
const MAX_BODY_BYTES = 16 * 1024

// Callback interne du worker (pas de session utilisateur) : seule la signature HMAC fait foi.
// Le worker relance tant qu'il ne reçoit pas un 2xx ; une erreur 4xx arrête les relances.
export default defineEventHandler(async (event) => {
  const body = (await readRawBody(event, 'utf8')) ?? ''
  if (Buffer.byteLength(body) > MAX_BODY_BYTES) {
    throw createError({ statusCode: 413, statusMessage: 'Payload Too Large' })
  }

  const check = verifySignature(
    useServerEnv().INTERNAL_CALLBACK_SECRET,
    {
      timestamp: getHeader(event, SIGNATURE_HEADERS.timestamp),
      nonce: getHeader(event, SIGNATURE_HEADERS.nonce),
      signature: getHeader(event, SIGNATURE_HEADERS.signature),
    },
    body,
  )
  if (!check.valid) {
    logger.warn('rejected callback', { reason: check.reason })
    throw createError({ statusCode: 401, statusMessage: 'Unauthorized' })
  }

  const parsed = jobCallbackSchema.safeParse(parseJson(body))
  if (!parsed.success) throw createError({ statusCode: 400, statusMessage: 'Bad Request' })
  const callback = parsed.data

  const job = await useDb().query.jobs.findFirst({ where: eq(jobs.id, callback.jobId) })
  if (!job) throw createError({ statusCode: 404, statusMessage: 'Not Found' })

  const outcome = await applyJobCallback(job, callback, check.nonce)
  logger.info('callback received', { jobId: job.id, eventKey: callback.eventKey, outcome })

  // Parcours automatique : la fin d'une détection réussie déclenche la génération du code.
  if (outcome === 'applied' && callback.event === 'succeeded' && job.type === 'detection') {
    const updated = await useDb().query.jobs.findFirst({ where: eq(jobs.id, job.id) })
    if (updated) await launchGeneration(updated)
  }
  return { outcome }
})
