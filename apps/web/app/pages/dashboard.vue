<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

const { t } = useI18n()

useHead({ title: t('dashboard.title') })
</script>

<template>
  <div class="space-y-6">
    <PageHeader :title="t('dashboard.title')">
      <Button as-child>
        <NuxtLink to="/projects/new">{{ t('dashboard.create') }}</NuxtLink>
      </Button>
    </PageHeader>

    <Card>
      <CardContent class="py-10 text-center text-muted-foreground">
        {{ t('dashboard.empty') }}
      </CardContent>
    </Card>
  </div>
</template>
