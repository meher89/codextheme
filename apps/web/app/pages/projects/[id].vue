<script setup lang="ts">
const { t } = useI18n()

useHead({ title: t('project.title') })
</script>

<template>
  <PageHeader :title="t('project.title')" :description="t('project.description')" />
</template>
