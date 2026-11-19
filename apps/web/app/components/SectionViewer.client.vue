<script setup lang="ts">
// Affiche l'image et les sections détectées par l'IA (lecture seule).
// Le suffixe « .client » : Konva dessine dans un <canvas>, qui n'existe que dans le navigateur.
// Ce composant sert de base à l'éditeur de zones (phase 3).
import type { IrDocument, Section } from '@codextheme/schema'
import { useResizeObserver } from '@vueuse/core'
import {
  Image as VImage,
  Label as VLabel,
  Layer as VLayer,
  Rect as VRect,
  Stage as VStage,
  Tag as VTag,
  Text as VText,
  useImage,
} from 'vue-konva'

const props = defineProps<{ imageUrl: string; ir: IrDocument }>()

const { t } = useI18n()
const container = useTemplateRef<HTMLDivElement>('container')
const containerWidth = ref(0)
const activeId = ref<string | null>(null)
const [image, imageStatus] = useImage(() => props.imageUrl)

useResizeObserver(container, ([entry]) => {
  containerWidth.value = entry?.contentRect.width ?? 0
})

// L'image est dessinée à la taille de l'IR (normalisée), puis tout est réduit pour tenir
// dans la largeur disponible.
const scale = computed(() =>
  props.ir.image.width ? Math.min(1, containerWidth.value / props.ir.image.width) : 1,
)
const stageConfig = computed(() => ({
  width: props.ir.image.width * scale.value,
  height: props.ir.image.height * scale.value,
  scaleX: scale.value,
  scaleY: scale.value,
}))
const imageConfig = computed(() => ({
  image: image.value,
  width: props.ir.image.width,
  height: props.ir.image.height,
}))

// Épaisseurs et tailles de texte constantes à l'écran, quelle que soit la réduction.
const onScreen = (pixels: number) => pixels / (scale.value || 1)

function rectConfig(section: Section) {
  const color = sectionColor(section.category)
  const active = activeId.value === section.id
  return {
    ...section.bbox,
    stroke: color,
    strokeWidth: onScreen(active ? 4 : 2),
    fill: active ? `${color}33` : undefined,
  }
}

function labelConfig(section: Section) {
  return { x: section.bbox.x, y: section.bbox.y }
}

function tagConfig(section: Section) {
  return { fill: sectionColor(section.category) }
}

function textConfig(section: Section) {
  return {
    text: section.name,
    fontSize: onScreen(13),
    padding: onScreen(4),
    fill: '#ffffff',
  }
}

const percent = (value: number) => Math.round(value * 100)
</script>

<template>
  <div class="grid gap-6 lg:grid-cols-[1fr_18rem]">
    <div
      ref="container"
      class="min-w-0 overflow-hidden rounded-md border bg-muted"
      role="img"
      :aria-label="t('sections.imageLabel', { count: ir.sections.length })"
    >
      <p v-if="imageStatus === 'error'" class="p-4 text-sm text-destructive">
        {{ t('sections.imageError') }}
      </p>
      <VStage v-else-if="containerWidth" :config="stageConfig">
        <VLayer>
          <VImage v-if="image" :config="imageConfig" />
          <template v-for="section in ir.sections" :key="section.id">
            <VRect
              :config="rectConfig(section)"
              @mouseenter="activeId = section.id"
              @mouseleave="activeId = null"
            />
            <VLabel :config="labelConfig(section)">
              <VTag :config="tagConfig(section)" />
              <VText :config="textConfig(section)" />
            </VLabel>
          </template>
        </VLayer>
      </VStage>
    </div>

    <section :aria-label="t('sections.listTitle')">
      <h2 class="mb-3 text-sm font-semibold">
        {{ t('sections.listTitle') }} ({{ ir.sections.length }})
      </h2>
      <p v-if="!ir.sections.length" class="text-sm text-muted-foreground">
        {{ t('sections.empty') }}
      </p>
      <ul class="space-y-1">
        <li v-for="section in ir.sections" :key="section.id">
          <button
            type="button"
            class="flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-left text-sm hover:bg-muted focus-visible:bg-muted focus-visible:outline-none"
            :class="{ 'bg-muted': activeId === section.id }"
            @mouseenter="activeId = section.id"
            @mouseleave="activeId = null"
            @focus="activeId = section.id"
            @blur="activeId = null"
          >
            <span
              class="size-3 shrink-0 rounded-sm"
              :style="{ backgroundColor: sectionColor(section.category) }"
              aria-hidden="true"
            />
            <span class="min-w-0 flex-1">
              <span class="block truncate font-medium">{{ section.name }}</span>
              <span class="block text-xs text-muted-foreground">
                {{ t(`sections.categories.${section.category}`) }}
              </span>
            </span>
            <span class="text-xs tabular-nums text-muted-foreground">
              {{ t('sections.confidence', { value: percent(section.confidence) }) }}
            </span>
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>
