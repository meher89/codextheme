<script setup lang="ts">
const { t } = useI18n()

useHead({ title: t('login.title') })
</script>

<template>
  <div class="mx-auto max-w-md">
    <Card>
      <CardHeader>
        <CardTitle as="h1">{{ t('login.title') }}</CardTitle>
        <CardDescription>{{ t('login.description') }}</CardDescription>
      </CardHeader>
      <CardContent>
        <Button class="w-full" size="lg" type="button">{{ t('login.google') }}</Button>
      </CardContent>
    </Card>
  </div>
</template>
