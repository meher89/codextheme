<script setup lang="ts">
import { toast } from 'vue-sonner'

const { t } = useI18n()
const route = useRoute()

useHead({ title: t('login.title') })

// N'accepte qu'un chemin interne, pour éviter une redirection vers un site externe.
const redirectTo = computed(() => {
  const redirect = route.query.redirect
  return typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')
    ? redirect
    : '/dashboard'
})

const { user } = await useCurrentUser()
if (user.value) {
  await navigateTo(redirectTo.value, { replace: true })
}

const pending = ref(false)

async function onSignIn() {
  pending.value = true
  try {
    await signInWithGoogle(redirectTo.value)
  } catch {
    pending.value = false
    toast.error(t('login.error'))
  }
}
</script>

<template>
  <div class="mx-auto max-w-md">
    <Card>
      <CardHeader>
        <CardTitle as="h1">{{ t('login.title') }}</CardTitle>
        <CardDescription>{{ t('login.description') }}</CardDescription>
      </CardHeader>
      <CardContent>
        <Button class="w-full" size="lg" type="button" :disabled="pending" @click="onSignIn">
          {{ pending ? t('login.redirecting') : t('login.google') }}
        </Button>
      </CardContent>
    </Card>
  </div>
</template>
