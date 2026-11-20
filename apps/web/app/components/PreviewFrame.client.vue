<script setup lang="ts">
const props = defineProps<{ projectId: string }>()
const { t } = useI18n()

const previewUrl = computed(() => `/api/projects/${props.projectId}/preview`)

const viewports = [
  { key: 'mobile', width: 375, icon: 'smartphone' },
  { key: 'tablet', width: 768, icon: 'tablet' },
  { key: 'desktop', width: 1280, icon: 'monitor' },
] as const

type ViewportKey = (typeof viewports)[number]['key']
const activeViewport = ref<ViewportKey>('desktop')
const activeWidth = computed(
  () => viewports.find((v) => v.key === activeViewport.value)?.width ?? 1280,
)

const { data: html, status } = useFetch(previewUrl, { server: false })
const loading = computed(() => status.value === 'pending')
</script>

<template>
  <div class="space-y-3">
    <div class="flex items-center gap-2">
      <Button
        v-for="vp in viewports"
        :key="vp.key"
        size="sm"
        :variant="activeViewport === vp.key ? 'default' : 'outline'"
        @click="activeViewport = vp.key"
      >
        {{ t(`preview.${vp.key}`) }}
      </Button>
    </div>

    <div v-if="loading" class="flex items-center justify-center py-12 text-muted-foreground">
      {{ t('preview.loading') }}
    </div>

    <div
      v-else-if="html"
      class="overflow-auto rounded-lg border bg-muted/30"
      :style="{ maxHeight: '80vh' }"
    >
      <iframe
        :srcdoc="(html as string)"
        sandbox="allow-scripts"
        :style="{ width: `${activeWidth}px`, minHeight: '600px', border: 'none', display: 'block', margin: '0 auto' }"
        :title="t('preview.title')"
      />
    </div>
  </div>
</template>
