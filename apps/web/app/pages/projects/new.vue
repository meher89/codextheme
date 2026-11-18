<script setup lang="ts">
const { t } = useI18n()

useHead({ title: t('newProject.title') })
</script>

<template>
  <PageHeader :title="t('newProject.title')" :description="t('newProject.description')" />
</template>
