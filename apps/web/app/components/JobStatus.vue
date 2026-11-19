<script setup lang="ts">
const props = defineProps<{ jobId: string }>()
// Prévient la page quand le job vient de se terminer pendant qu'on le suivait.
const emit = defineEmits<{ finished: [status: 'succeeded' | 'failed'] }>()

const { t, te } = useI18n()
const { job, finished } = useJobPolling(() => props.jobId)

watch(finished, (isFinished, wasFinished) => {
  const status = job.value?.status
  if (isFinished && !wasFinished && (status === 'succeeded' || status === 'failed')) {
    emit('finished', status)
  }
})

const stepLabel = computed(() => {
  const step = job.value?.step
  if (!step) return null
  return te(`jobs.steps.${step}`) ? t(`jobs.steps.${step}`) : step
})

const badgeVariant = computed(() => {
  if (job.value?.status === 'failed') return 'destructive'
  if (job.value?.status === 'succeeded') return 'default'
  return 'secondary'
})
</script>

<template>
  <Card v-if="job">
    <CardHeader>
      <div class="flex items-center justify-between gap-4">
        <CardTitle>{{ t(`jobs.type.${job.type}`) }}</CardTitle>
        <Badge :variant="badgeVariant">{{ t(`jobs.status.${job.status}`) }}</Badge>
      </div>
      <CardDescription v-if="stepLabel && job.status === 'running'">
        {{ t('jobs.step', { step: stepLabel }) }}
      </CardDescription>
    </CardHeader>
    <CardContent class="space-y-3">
      <div aria-live="polite">
        <Progress :model-value="job.progress" :aria-label="t('jobs.progressLabel')" />
        <p class="mt-1 text-sm text-muted-foreground">{{ job.progress }} %</p>
      </div>
      <Alert v-if="job.status === 'failed'" variant="destructive">
        <AlertTitle>{{ t('jobs.failedTitle') }}</AlertTitle>
        <AlertDescription>{{ t(`jobs.errors.${job.error ?? 'unknown'}`) }}</AlertDescription>
      </Alert>
    </CardContent>
  </Card>
</template>
