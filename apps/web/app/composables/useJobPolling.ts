const POLL_INTERVAL_MS = 2000
const TERMINAL_STATUSES = new Set(['succeeded', 'failed'])

// Interroge GET /api/jobs/:id toutes les 2 s jusqu'à la fin du job (SPEC : pas de SSE dans le MVP).
export function useJobPolling(jobId: MaybeRefOrGetter<string | null | undefined>) {
  const id = computed(() => toValue(jobId))
  const {
    data: job,
    refresh,
    error,
  } = useFetch(() => `/api/jobs/${id.value}`, {
    immediate: Boolean(id.value),
    watch: [id],
  })

  const finished = computed(() => (job.value ? TERMINAL_STATUSES.has(job.value.status) : false))
  let timer: ReturnType<typeof setTimeout> | undefined

  function schedule() {
    clearTimeout(timer)
    if (!id.value || finished.value || error.value) return
    timer = setTimeout(async () => {
      await refresh()
      schedule()
    }, POLL_INTERVAL_MS)
  }

  onMounted(schedule)
  watch([id, finished], schedule)
  onBeforeUnmount(() => clearTimeout(timer))

  return { job, finished, error }
}
