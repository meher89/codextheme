<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

// Parcours automatique (SPEC § 4) : détection, puis génération lancée par le serveur dès que la
// détection réussit, puis téléchargement du ZIP. La page suit les deux jobs.
const GENERATION_WAIT_MS = 2000
const GENERATION_WAIT_ATTEMPTS = 5

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const projectId = String(route.params.id)

const { data: project, error, refresh } = await useFetch(`/api/projects/${projectId}`)
if (error.value) {
  throw createError({ statusCode: error.value.statusCode ?? 404, fatal: true })
}

useHead({ title: () => project.value?.name ?? t('project.title') })

const detectionJob = computed(() => project.value?.jobs.find((job) => job.type === 'detection'))
const generationJob = computed(() => {
  const detectionCreatedAt = detectionJob.value?.createdAt
  return project.value?.jobs.find(
    (job) =>
      job.type === 'generation' && (!detectionCreatedAt || job.createdAt >= detectionCreatedAt),
  )
})
const detection = computed(() => project.value?.detection ?? null)
const imageUrl = computed(() => project.value?.imageUrl ?? null)
const zipReady = computed(() =>
  project.value?.jobs.some((job) => job.type === 'generation' && job.status === 'succeeded'),
)

const allFailed = computed(() => {
  const pJobs = project.value?.jobs ?? []
  return pJobs.length > 0 && pJobs.every((j) => j.status === 'failed')
})
const canRetry = computed(() => allFailed.value)
const canDelete = computed(() => {
  const pJobs = project.value?.jobs ?? []
  return pJobs.every((j) => j.status !== 'queued' && j.status !== 'running')
})
const canRegenerate = computed(() => Boolean(zipReady.value && canDelete.value))

const activeTab = ref<'preview' | 'code'>('preview')

const retrying = ref(false)
const regenerating = ref(false)
const deleting = ref(false)
const actionError = ref<string | null>(null)
const captchaToken = ref<string | null>(null)
const turnstile = useTemplateRef<{ reset: () => void }>('turnstile')

async function retryProject() {
  retrying.value = true
  actionError.value = null
  try {
    const result = await $fetch(`/api/projects/${projectId}/retry`, { method: 'POST' })
    await refresh()
    if (result.jobId && detectionJob.value) {
      retrying.value = false
    }
  } catch {
    actionError.value = t('project.retryError')
    retrying.value = false
  }
}

async function deleteProject() {
  if (!confirm(t('project.deleteConfirm'))) return
  deleting.value = true
  actionError.value = null
  try {
    await $fetch(`/api/projects/${projectId}`, { method: 'DELETE' })
    await router.replace('/projects')
  } catch {
    actionError.value = t('project.deleteError')
    deleting.value = false
  }
}

async function regenerateProject() {
  if (!captchaToken.value || !confirm(t('project.regenerateConfirm'))) return
  regenerating.value = true
  actionError.value = null
  try {
    await $fetch(`/api/projects/${projectId}/regenerate`, {
      method: 'POST',
      headers: { 'x-captcha-response': captchaToken.value },
    })
    captchaToken.value = null
    turnstile.value?.reset()
    await refresh()
  } catch {
    actionError.value = t('project.regenerateError')
    captchaToken.value = null
    turnstile.value?.reset()
  } finally {
    regenerating.value = false
  }
}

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

    <Card v-if="zipReady">
      <CardHeader>
        <div class="flex items-center gap-2">
          <Button
            size="sm"
            :variant="activeTab === 'preview' ? 'default' : 'outline'"
            @click="activeTab = 'preview'"
          >
            {{ t('preview.tab') }}
          </Button>
          <Button
            size="sm"
            :variant="activeTab === 'code' ? 'default' : 'outline'"
            @click="activeTab = 'code'"
          >
            {{ t('preview.codeTab') }}
          </Button>
        </div>
      </CardHeader>
      <CardContent>
        <PreviewFrame v-if="activeTab === 'preview'" :project-id="projectId" />
        <CodeViewer v-else :project-id="projectId" />
      </CardContent>
    </Card>

    <Card v-if="canRegenerate">
      <CardHeader>
        <CardTitle as="h2">{{ t('project.regenerateTitle') }}</CardTitle>
        <CardDescription>{{ t('project.regenerateDescription') }}</CardDescription>
      </CardHeader>
      <CardContent class="space-y-4">
        <ClientOnly>
          <TurnstileWidget
            ref="turnstile"
            @verified="captchaToken = $event"
            @expired="captchaToken = null"
            @error="actionError = t('project.captchaError')"
          />
        </ClientOnly>
        <Button :disabled="!captchaToken || regenerating" @click="regenerateProject">
          {{ regenerating ? t('project.regenerating') : t('project.regenerate') }}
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

    <Alert v-if="actionError" variant="destructive">
      <AlertDescription>{{ actionError }}</AlertDescription>
    </Alert>

    <div class="flex gap-3">
      <Button v-if="canRetry" :disabled="retrying" @click="retryProject">
        {{ retrying ? t('project.retrying') : t('project.retry') }}
      </Button>
      <Button v-if="canDelete" variant="destructive" :disabled="deleting" @click="deleteProject">
        {{ deleting ? t('project.deleting') : t('project.delete') }}
      </Button>
    </div>
  </div>
</template>
