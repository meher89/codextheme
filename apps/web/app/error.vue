<script setup lang="ts">
import type { NuxtError } from '#app'

const props = defineProps<{ error: NuxtError }>()
const { t } = useI18n()

const message = computed(() =>
  props.error.statusCode === 404 ? t('errors.notFound') : t('errors.generic'),
)

useHead({ title: message })
</script>

<template>
  <NuxtLayout>
    <div class="space-y-4 py-16 text-center">
      <p class="text-6xl font-bold text-muted-foreground">{{ error.statusCode }}</p>
      <h1 class="text-2xl font-semibold">{{ message }}</h1>
      <Button @click="clearError({ redirect: '/' })">{{ t('errors.backHome') }}</Button>
    </div>
  </NuxtLayout>
</template>
