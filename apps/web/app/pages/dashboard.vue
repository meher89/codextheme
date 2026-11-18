<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

const { t } = useI18n()

useHead({ title: t('dashboard.title') })

const { data: quota } = await useFetch('/api/me/quota')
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

    <Card>
      <CardContent class="py-10 text-center text-muted-foreground">
        {{ t('dashboard.empty') }}
      </CardContent>
    </Card>
  </div>
</template>
