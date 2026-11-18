<script setup lang="ts">
const { t } = useI18n()
const { user } = await useCurrentUser()

useHead({ title: '' })

const steps = ['upload', 'detect', 'edit', 'export'] as const
</script>

<template>
  <div class="space-y-12">
    <section class="space-y-4 py-8 text-center">
      <h1 class="text-4xl font-bold tracking-tight">{{ t('home.title') }}</h1>
      <p class="mx-auto max-w-2xl text-lg text-muted-foreground">{{ t('app.tagline') }}</p>
      <Button size="lg" as-child>
        <NuxtLink :to="user ? '/dashboard' : '/login'">{{ t('home.cta') }}</NuxtLink>
      </Button>
    </section>

    <section class="space-y-4">
      <h2 class="text-2xl font-semibold">{{ t('home.steps.title') }}</h2>
      <ol class="grid gap-4 sm:grid-cols-2">
        <li v-for="(step, index) in steps" :key="step">
          <Card class="h-full">
            <CardHeader>
              <CardTitle>{{ index + 1 }}.</CardTitle>
              <CardDescription>{{ t(`home.steps.${step}`) }}</CardDescription>
            </CardHeader>
          </Card>
        </li>
      </ol>
    </section>
  </div>
</template>
