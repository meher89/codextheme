<script setup lang="ts">
const { t } = useI18n()
</script>

<template>
  <header class="border-b">
    <div class="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4">
      <NuxtLink to="/" class="font-semibold">{{ t('app.name') }}</NuxtLink>

      <nav :aria-label="t('nav.mainLabel')" class="flex items-center gap-2">
        <Button variant="ghost" as-child>
          <NuxtLink to="/dashboard">{{ t('nav.dashboard') }}</NuxtLink>
        </Button>
        <Button as-child>
          <NuxtLink to="/login">{{ t('nav.login') }}</NuxtLink>
        </Button>
      </nav>
    </div>
  </header>
</template>
