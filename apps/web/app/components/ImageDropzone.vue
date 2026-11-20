<script setup lang="ts">
// Zone de dépôt : glisser-déposer ou sélection de fichier, avec aperçu et vérifications immédiates.
// `compact` : version réduite, pour les lignes du mode « composants séparés ».
const props = defineProps<{ compact?: boolean }>()
const emit = defineEmits<{
  selected: [file: File]
  invalid: [code: UploadErrorCode]
}>()

const { t } = useI18n()
const input = useTemplateRef<HTMLInputElement>('input')
const dragging = ref(false)
const previewUrl = ref<string | null>(null)
const fileInfo = ref<string | null>(null)

const accept = imageContentTypes.join(',')

async function handleFile(file: File | undefined) {
  if (!file) return
  try {
    const { width, height } = await checkImageFile(file)
    if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = URL.createObjectURL(file)
    fileInfo.value = t('upload.fileInfo', {
      name: file.name,
      width,
      height,
      size: (file.size / 1024 / 1024).toFixed(1),
    })
    emit('selected', file)
  } catch (error) {
    emit('invalid', error instanceof UploadError ? error.code : 'unreadable')
  }
}

function onDrop(event: DragEvent) {
  dragging.value = false
  void handleFile(event.dataTransfer?.files[0])
}

function onChange(event: Event) {
  const target = event.target as HTMLInputElement
  void handleFile(target.files?.[0])
  target.value = ''
}

onBeforeUnmount(() => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
})
</script>

<template>
  <div class="space-y-3">
    <button
      type="button"
      class="flex w-full flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-6 text-center transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      :class="[
        props.compact ? 'min-h-28' : 'min-h-48',
        dragging ? 'border-primary bg-muted' : 'border-border hover:bg-muted/50',
      ]"
      :aria-label="t('upload.dropLabel')"
      @click="input?.click()"
      @dragover.prevent="dragging = true"
      @dragleave.prevent="dragging = false"
      @drop.prevent="onDrop"
    >
      <img
        v-if="previewUrl"
        :src="previewUrl"
        :alt="t('upload.previewAlt')"
        class="rounded object-contain"
        :class="props.compact ? 'max-h-24' : 'max-h-64'"
      />
      <template v-else>
        <span class="font-medium">{{ t('upload.dropTitle') }}</span>
        <span class="text-sm text-muted-foreground">{{ t('upload.dropHint') }}</span>
      </template>
    </button>
    <p v-if="fileInfo" class="text-sm text-muted-foreground">{{ fileInfo }}</p>
    <input ref="input" type="file" class="sr-only" :accept="accept" @change="onChange" />
  </div>
</template>
