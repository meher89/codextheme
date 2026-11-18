<script setup lang="ts">
// Widget anti-robots Cloudflare Turnstile. Émet le jeton à envoyer au serveur
// (en-tête x-captcha-response). Un jeton ne sert qu'une fois : appeler reset() après usage.
const emit = defineEmits<{
  verified: [token: string]
  expired: []
  error: []
}>()

const siteKey = useRuntimeConfig().public.turnstileSiteKey
const container = useTemplateRef<HTMLDivElement>('container')
let widgetId: string | undefined

onMounted(async () => {
  if (!container.value) return
  try {
    const turnstile = await loadTurnstile()
    widgetId = turnstile.render(container.value, {
      sitekey: siteKey,
      callback: (token) => emit('verified', token),
      'expired-callback': () => emit('expired'),
      'error-callback': () => emit('error'),
      theme: 'auto',
      language: 'fr',
    })
  } catch {
    emit('error')
  }
})

onBeforeUnmount(() => {
  if (widgetId) window.turnstile?.remove(widgetId)
})

defineExpose({
  reset: () => {
    if (widgetId) window.turnstile?.reset(widgetId)
  },
})
</script>

<template>
  <div ref="container" class="flex min-h-[65px] justify-center" />
</template>
