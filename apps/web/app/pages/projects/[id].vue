<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

// Parcours automatique (SPEC § 4) : détection, puis génération lancée par le serveur dès que la
// détection réussit, puis téléchargement du ZIP. La page suit les deux jobs.
const GENERATION_WAIT_MS = 2000
const GENERATION_WAIT_ATTEMPTS = 5

const { t } = useI18n()
const route = useRoute()
const projectId = String(route.params.id)

const { data: project, error, refresh } = await useFetch(`/api/projects/${projectId}`)
if (error.value) {
  throw createError({ statusCode: error.value.statusCode ?? 404, fatal: true })
}

useHead({ title: () => project.value?.name ?? t('project.title') })

const detectionJob = computed(() => project.value?.jobs.find((job) => job.type === 'detection'))
const generationJob = computed(() => project.value?.jobs.find((job) => job.type === 'generation'))
const detection = computed(() => project.value?.detection ?? null)
const imageUrl = computed(() => project.value?.imageUrl ?? null)
const zipReady = computed(() => generationJob.value?.status === 'succeeded')

// La génération est créée par le serveur juste après la fin de la détection : on recharge la
// page jusqu'à la voir apparaître (quelques secondes au plus).
async function onDetectionFinished(status: 'succeeded' | 'failed') {
  await refresh()
  if (status !== 'succeeded' || !detection.value?.ir.sections.length) return
  for (let attempt = 0; attempt < GENERATION_WAIT_ATTEMPTS && !generationJob.value; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, GENERATION_WAIT_MS))
    await refresh()
  }
}
</script>

<template>
  <div v-if="project" class="space-y-6">
    <PageHeader :title="project.name" :description="t('project.description')" />

    <JobStatus v-if="detectionJob" :job-id="detectionJob.id" @finished="onDetectionFinished" />
    <Alert v-else>
      <AlertTitle>{{ t('project.noJobTitle') }}</AlertTitle>
      <AlertDescription>{{ t('project.noJob') }}</AlertDescription>
    </Alert>

    <JobStatus v-if="generationJob" :job-id="generationJob.id" @finished="refresh()" />

    <Card v-if="zipReady">
      <CardHeader>
        <CardTitle as="h2">{{ t('project.downloadTitle') }}</CardTitle>
        <CardDescription>{{ t('project.downloadDescription') }}</CardDescription>
      </CardHeader>
      <CardContent>
        <Button as-child size="lg">
          <a :href="`/api/projects/${projectId}/export`" download>
            {{ t('project.download') }}
          </a>
        </Button>
      </CardContent>
    </Card>

    <Card v-if="detection && imageUrl">
      <CardHeader>
        <CardTitle as="h2">{{ t('project.resultTitle') }}</CardTitle>
        <CardDescription>{{ t('project.resultDescription') }}</CardDescription>
      </CardHeader>
      <CardContent>
        <SectionViewer :image-url="imageUrl" :ir="detection.ir" />
      </CardContent>
    </Card>
  </div>
</template>
