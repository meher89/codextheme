<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

const { t } = useI18n()
const route = useRoute()

const { data: project, error, refresh } = await useFetch(`/api/projects/${String(route.params.id)}`)
if (error.value) {
  throw createError({ statusCode: error.value.statusCode ?? 404, fatal: true })
}

useHead({ title: () => project.value?.name ?? t('project.title') })

const latestJobId = computed(() => project.value?.jobs[0]?.id ?? null)
const detection = computed(() => project.value?.detection ?? null)
const imageUrl = computed(() => project.value?.imageUrl ?? null)
</script>

<template>
  <div v-if="project" class="space-y-6">
    <PageHeader :title="project.name" :description="t('project.description')" />

    <JobStatus v-if="latestJobId" :job-id="latestJobId" @finished="refresh()" />
    <Alert v-else>
      <AlertTitle>{{ t('project.noJobTitle') }}</AlertTitle>
      <AlertDescription>{{ t('project.noJob') }}</AlertDescription>
    </Alert>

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
