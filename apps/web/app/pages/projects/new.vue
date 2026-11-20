<script setup lang="ts">
import { toast } from 'vue-sonner'
import type { ComponentRow } from '~/utils/componentRows'

definePageMeta({ middleware: 'auth' })

type Mode = 'page' | 'components'

const { t } = useI18n()
useHead({ title: t('newProject.title') })

const mode = ref<Mode>('page')
const file = ref<File | null>(null)
const rows = ref<ComponentRow[]>([newComponentRow('header')])
const name = ref('')
const retentionConsent = ref(false)
const captchaToken = ref<string | null>(null)
const showRowErrors = ref(false)
const turnstile = useTemplateRef<{ reset: () => void }>('turnstile')
const { upload, progress, uploading } = useImageUpload()

const rowErrors = computed(() => componentRowErrors(rows.value))
const rowsValid = computed(() => rowErrors.value.every((error) => error === null))
// Quota : 1 page par capture en mode page, 1 page par image en mode composants (SPEC § 3).
const pages = computed(() => (mode.value === 'page' ? 1 : rows.value.length))
const filesReady = computed(() => (mode.value === 'page' ? Boolean(file.value) : rowsValid.value))
const canSubmit = computed(
  () => Boolean(name.value.trim() && captchaToken.value) && !uploading.value,
)

function onSelected(selected: File) {
  file.value = selected
  if (!name.value) name.value = selected.name.replace(/\.[^.]+$/, '').slice(0, 120)
}

function addRow() {
  if (rows.value.length >= MAX_COMPONENT_IMAGES) return
  rows.value.push(newComponentRow(nextSuggestedKind(rows.value)))
}

function removeRow(id: string) {
  rows.value = rows.value.filter((row) => row.id !== id)
}

function rowErrorText(index: number): string | null {
  const error = rowErrors.value[index]
  return showRowErrors.value && error ? t(`newProject.components.errors.${error}`) : null
}

function showError(code: UploadErrorCode) {
  toast.error(t(`upload.errors.${code}`))
}

async function onSubmit() {
  showRowErrors.value = true
  if (!filesReady.value || !captchaToken.value) return
  const common = {
    name: name.value.trim(),
    retentionConsent: retentionConsent.value,
    captchaToken: captchaToken.value,
  }
  try {
    const projectId = await upload(
      mode.value === 'page'
        ? { mode: 'page', file: file.value as File, ...common }
        : {
            mode: 'components',
            components: rows.value.map((row) => ({
              file: row.file as File,
              kind: row.kind,
              name: row.name,
            })),
            ...common,
          },
    )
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
      <fieldset class="space-y-2">
        <legend class="text-sm font-medium">{{ t('newProject.mode.label') }}</legend>
        <div class="grid gap-3 sm:grid-cols-2">
          <label
            v-for="option in ['page', 'components'] as const"
            :key="option"
            class="flex cursor-pointer gap-3 rounded-lg border p-4 has-checked:border-primary has-checked:bg-muted"
          >
            <input v-model="mode" type="radio" name="mode" :value="option" class="mt-1" />
            <span>
              <span class="block font-medium">{{ t(`newProject.mode.${option}`) }}</span>
              <span class="block text-sm text-muted-foreground">
                {{ t(`newProject.mode.${option}Help`) }}
              </span>
            </span>
          </label>
        </div>
      </fieldset>

      <ImageDropzone v-if="mode === 'page'" @selected="onSelected" @invalid="showError" />

      <div v-else class="space-y-4">
        <ComponentImageRow
          v-for="(row, index) in rows"
          :key="row.id"
          v-model="rows[index]!"
          :index="index"
          :error="rowErrorText(index)"
          :removable="rows.length > 1"
          @remove="removeRow(row.id)"
          @invalid="showError"
        />
        <div class="flex flex-wrap items-center justify-between gap-3">
          <Button
            type="button"
            variant="outline"
            :disabled="rows.length >= MAX_COMPONENT_IMAGES"
            @click="addRow"
          >
            {{ t('newProject.components.add') }}
          </Button>
          <span class="text-sm text-muted-foreground">
            {{
              t('newProject.components.count', { count: rows.length, max: MAX_COMPONENT_IMAGES })
            }}
          </span>
        </div>
      </div>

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

      <p class="text-sm text-muted-foreground">
        {{ t('newProject.pages', { count: pages }, pages) }}
      </p>

      <Button type="submit" class="w-full" size="lg" :disabled="!canSubmit">
        {{ uploading ? t('upload.sending') : t('newProject.submit') }}
      </Button>
    </form>
  </div>
</template>
