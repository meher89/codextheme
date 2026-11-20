<script setup lang="ts">
import * as monaco from 'monaco-editor'

const props = defineProps<{ projectId: string }>()
const { t } = useI18n()

interface CodeFile {
  path: string
  content: string
}

const { data: files, status } = useFetch<CodeFile[]>(
  `/api/projects/${props.projectId}/files`,
  { server: false },
)
const loading = computed(() => status.value === 'pending')

const activeFile = ref(0)
const currentFile = computed(() => files.value?.[activeFile.value])

const editorContainer = ref<HTMLDivElement | null>(null)
let editor: monaco.editor.IStandaloneCodeEditor | null = null

function languageOf(path: string): string {
  if (path.endsWith('.html')) return 'html'
  if (path.endsWith('.css')) return 'css'
  return 'plaintext'
}

function createEditor() {
  if (!editorContainer.value || !currentFile.value) return
  if (editor) editor.dispose()
  editor = monaco.editor.create(editorContainer.value, {
    value: currentFile.value.content,
    language: languageOf(currentFile.value.path),
    readOnly: true,
    minimap: { enabled: false },
    scrollBeyondLastLine: false,
    automaticLayout: true,
    fontSize: 13,
    lineNumbers: 'on',
    wordWrap: 'on',
    theme: 'vs-dark',
  })
}

watch(currentFile, () => {
  if (!currentFile.value) return
  if (editor) {
    const model = editor.getModel()
    if (model) {
      model.setValue(currentFile.value.content)
      monaco.editor.setModelLanguage(model, languageOf(currentFile.value.path))
    }
  } else {
    nextTick(createEditor)
  }
})

onMounted(() => {
  if (currentFile.value) nextTick(createEditor)
})

onBeforeUnmount(() => {
  editor?.dispose()
  editor = null
})
</script>

<template>
  <div class="space-y-3">
    <div v-if="loading" class="flex items-center justify-center py-12 text-muted-foreground">
      {{ t('preview.loading') }}
    </div>

    <template v-else-if="files?.length">
      <div class="flex flex-wrap gap-1">
        <Button
          v-for="(file, index) in files"
          :key="file.path"
          size="sm"
          :variant="activeFile === index ? 'default' : 'outline'"
          @click="activeFile = index"
        >
          {{ file.path }}
        </Button>
      </div>

      <div
        ref="editorContainer"
        class="rounded-lg border overflow-hidden"
        :style="{ height: '500px' }"
      />
    </template>

    <div v-else class="py-8 text-center text-muted-foreground">
      {{ t('preview.noFiles') }}
    </div>
  </div>
</template>
