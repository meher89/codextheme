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

const turnstile = useTemplateRef<{ reset: () => void }>('turnstile')
const captchaToken = ref<string | null>(null)
const pending = ref(false)

function resetCaptcha() {
  captchaToken.value = null
  turnstile.value?.reset()
}

async function onSignIn() {
  if (!captchaToken.value) return
  pending.value = true
  const started = await signInWithGoogle(redirectTo.value, captchaToken.value).catch(() => false)
  if (!started) {
    pending.value = false
    resetCaptcha()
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
      <CardContent class="space-y-4">
        <ClientOnly>
          <TurnstileWidget
            ref="turnstile"
            @verified="captchaToken = $event"
            @expired="captchaToken = null"
            @error="toast.error(t('login.captchaError'))"
          />
        </ClientOnly>
        <Button
          class="w-full"
          size="lg"
          type="button"
          :disabled="pending || !captchaToken"
          @click="onSignIn"
        >
          {{ pending ? t('login.redirecting') : t('login.google') }}
        </Button>
      </CardContent>
    </Card>
  </div>
</template>
