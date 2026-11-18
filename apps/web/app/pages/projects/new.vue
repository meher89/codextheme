<script setup lang="ts">
import { toast } from 'vue-sonner'

definePageMeta({ middleware: 'auth' })

const { t } = useI18n()
useHead({ title: t('newProject.title') })

const file = ref<File | null>(null)
const name = ref('')
const retentionConsent = ref(false)
const captchaToken = ref<string | null>(null)
const turnstile = useTemplateRef<{ reset: () => void }>('turnstile')
const { upload, progress, uploading } = useImageUpload()

const canSubmit = computed(
  () => Boolean(file.value && name.value.trim() && captchaToken.value) && !uploading.value,
)

function onSelected(selected: File) {
  file.value = selected
  if (!name.value) name.value = selected.name.replace(/\.[^.]+$/, '').slice(0, 120)
}

function showError(code: UploadErrorCode) {
  toast.error(t(`upload.errors.${code}`))
}

async function onSubmit() {
  if (!file.value || !captchaToken.value) return
  try {
    const projectId = await upload({
      file: file.value,
      name: name.value.trim(),
      retentionConsent: retentionConsent.value,
      captchaToken: captchaToken.value,
    })
    await navigateTo(`/projects/${projectId}`)
  } catch (error) {
    showError(error instanceof UploadError ? error.code : 'failed')
    captchaToken.value = null
    turnstile.value?.reset()
  }
}
</script>

<template>
  <div class="mx-auto max-w-2xl space-y-6">
    <PageHeader :title="t('newProject.title')" :description="t('newProject.description')" />

    <form class="space-y-6" @submit.prevent="onSubmit">
      <ImageDropzone @selected="onSelected" @invalid="showError" />

      <div class="space-y-2">
        <Label for="project-name">{{ t('newProject.nameLabel') }}</Label>
        <Input id="project-name" v-model="name" maxlength="120" required />
      </div>

      <div class="flex items-start gap-3">
        <Checkbox id="retention-consent" v-model="retentionConsent" />
        <div class="space-y-1">
          <Label for="retention-consent" class="leading-snug">
            {{ t('newProject.consent.label') }}
          </Label>
          <p class="text-sm text-muted-foreground">{{ t('newProject.consent.help') }}</p>
        </div>
      </div>

      <ClientOnly>
        <TurnstileWidget
          ref="turnstile"
          @verified="captchaToken = $event"
          @expired="captchaToken = null"
          @error="toast.error(t('login.captchaError'))"
        />
      </ClientOnly>

      <div v-if="uploading" class="space-y-1">
        <Progress :model-value="progress" />
        <p class="text-sm text-muted-foreground">{{ t('upload.progress', { progress }) }}</p>
      </div>

      <Button type="submit" class="w-full" size="lg" :disabled="!canSubmit">
        {{ uploading ? t('upload.sending') : t('newProject.submit') }}
      </Button>
    </form>
  </div>
</template>
