<script setup lang="ts">
const { t } = useI18n()
const { user } = await useCurrentUser()
</script>

<template>
  <header class="border-b">
    <div class="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4">
      <NuxtLink to="/" class="font-semibold">{{ t('app.name') }}</NuxtLink>

      <nav :aria-label="t('nav.mainLabel')" class="flex items-center gap-2">
        <template v-if="user">
          <Button variant="ghost" as-child>
            <NuxtLink to="/dashboard">{{ t('nav.dashboard') }}</NuxtLink>
          </Button>
          <span class="hidden text-sm text-muted-foreground sm:inline">{{ user.name }}</span>
          <Button variant="outline" type="button" @click="signOut">{{ t('nav.logout') }}</Button>
        </template>
        <Button v-else as-child>
          <NuxtLink to="/login">{{ t('nav.login') }}</NuxtLink>
        </Button>
      </nav>
    </div>
  </header>
</template>
