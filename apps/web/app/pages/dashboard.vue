<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

const { t, d } = useI18n()

useHead({ title: t('dashboard.title') })

const [{ data: quota }, { data: projects }] = await Promise.all([
  useFetch('/api/me/quota'),
  useFetch('/api/projects'),
])
</script>

<template>
  <div class="space-y-6">
    <PageHeader :title="t('dashboard.title')">
      <div class="flex items-center gap-3">
        <Badge v-if="quota" variant="secondary">
          {{ t('dashboard.quota', { used: quota.used, limit: quota.limit }) }}
        </Badge>
        <Button v-if="quota && quota.remaining > 0" as-child>
          <NuxtLink to="/projects/new">{{ t('dashboard.create') }}</NuxtLink>
        </Button>
      </div>
    </PageHeader>

    <Alert v-if="quota && quota.remaining === 0">
      <AlertTitle>{{ t('dashboard.quotaReachedTitle') }}</AlertTitle>
      <AlertDescription>{{ t('dashboard.quotaReached') }}</AlertDescription>
    </Alert>

    <ul v-if="projects && projects.length > 0" class="grid gap-4 sm:grid-cols-2">
      <li v-for="project in projects" :key="project.id">
        <NuxtLink :to="`/projects/${project.id}`" class="block h-full">
          <Card class="h-full transition-colors hover:bg-muted/50">
            <CardHeader>
              <CardTitle>{{ project.name }}</CardTitle>
              <CardDescription>{{ d(new Date(project.createdAt), 'short') }}</CardDescription>
            </CardHeader>
            <CardContent>
              <Badge variant="outline">
                {{
                  project.latestJob
                    ? t(`jobs.status.${project.latestJob.status}`)
                    : t('project.noJobTitle')
                }}
              </Badge>
            </CardContent>
          </Card>
        </NuxtLink>
      </li>
    </ul>

    <Card v-else>
      <CardContent class="py-10 text-center text-muted-foreground">
        {{ t('dashboard.empty') }}
      </CardContent>
    </Card>
  </div>
</template>
