import type { JobRequest } from '@codextheme/schema'

const DISPATCH_TIMEOUT_MS = 5000
const DISPATCH_RETRIES = 2

// Envoie une demande de traitement au worker (POST /jobs), signée avec le secret interne.
// Le corps est sérialisé une seule fois : la signature porte exactement sur les octets envoyés.
export async function dispatchJobToWorker(request: JobRequest): Promise<void> {
  const env = useServerEnv()
  const body = JSON.stringify(request)
  await $fetch(`${env.WORKER_URL}/jobs`, {
    method: 'POST',
    body,
    headers: {
      'Content-Type': 'application/json',
      ...signBody(env.INTERNAL_CALLBACK_SECRET, body),
    },
    timeout: DISPATCH_TIMEOUT_MS,
    retry: DISPATCH_RETRIES,
    retryStatusCodes: [502, 503, 504],
  })
}

export function jobCallbackUrl(): string {
  return `${useServerEnv().WEB_URL}/api/internal/jobs/callback`
}
