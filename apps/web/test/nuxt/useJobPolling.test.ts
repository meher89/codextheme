import { mountSuspended, registerEndpoint } from '@nuxt/test-utils/runtime'
import { describe, expect, it } from 'vitest'
import { defineComponent, h } from 'vue'
import { useJobPolling } from '~/composables/useJobPolling'

const statuses = ['queued', 'running', 'succeeded']

function waitFor(condition: () => boolean, timeoutMs: number): Promise<void> {
  const started = Date.now()
  return new Promise((resolve, reject) => {
    const tick = () => {
      if (condition()) return resolve()
      if (Date.now() - started > timeoutMs) return reject(new Error('délai dépassé'))
      setTimeout(tick, 50)
    }
    tick()
  })
}

describe('useJobPolling', () => {
  it('interroge le serveur toutes les 2 s puis s’arrête quand le job est terminé', async () => {
    let calls = 0
    registerEndpoint('/api/jobs/job-1', () => {
      const status = statuses[Math.min(calls, statuses.length - 1)]
      calls++
      return { id: 'job-1', type: 'detection', status, progress: status === 'succeeded' ? 100 : 10 }
    })

    let state: ReturnType<typeof useJobPolling> | undefined
    await mountSuspended(
      defineComponent({
        setup() {
          state = useJobPolling('job-1')
          return () => h('div')
        },
      }),
    )

    await waitFor(() => state?.finished.value === true, 7000)
    expect(state?.job.value?.status).toBe('succeeded')

    const callsAtEnd = calls
    await new Promise((resolve) => setTimeout(resolve, 2500))
    expect(calls).toBe(callsAtEnd)
  }, 15_000)
})
