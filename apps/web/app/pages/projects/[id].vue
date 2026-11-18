<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

const { t } = useI18n()
const route = useRoute()

const { data: project, error } = await useFetch(`/api/projects/${String(route.params.id)}`)
if (error.value) {
  throw createError({ statusCode: error.value.statusCode ?? 404, fatal: true })
}

useHead({ title: () => project.value?.name ?? t('project.title') })

const latestJobId = computed(() => project.value?.jobs[0]?.id ?? null)
</script>

<template>
  <div v-if="project" class="space-y-6">
    <PageHeader :title="project.name" :description="t('project.description')" />

    <JobStatus v-if="latestJobId" :job-id="latestJobId" />
    <Alert v-else>
      <AlertTitle>{{ t('project.noJobTitle') }}</AlertTitle>
      <AlertDescription>{{ t('project.noJob') }}</AlertDescription>
    </Alert>
  </div>
</template>
