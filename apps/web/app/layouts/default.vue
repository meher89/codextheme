<script setup lang="ts">
const { t } = useI18n()
const year = new Date().getFullYear()
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <AppHeader />

    <main class="mx-auto w-full max-w-5xl flex-1 px-4 py-10">
      <slot />
    </main>

    <footer class="border-t py-6 text-center text-sm text-muted-foreground">
      {{ t('footer.copyright', { year }) }}
    </footer>

    <Toaster rich-colors />
  </div>
</template>
