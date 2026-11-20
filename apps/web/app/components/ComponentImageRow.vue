<script setup lang="ts">
// Une ligne du mode « composants séparés » : type du composant, nom du fichier généré, image.
import type { ComponentRow } from '~/utils/componentRows'

const props = defineProps<{ index: number; error?: string | null; removable: boolean }>()
const row = defineModel<ComponentRow>({ required: true })
const emit = defineEmits<{ remove: []; invalid: [code: UploadErrorCode] }>()

const { t } = useI18n()
const kindId = computed(() => `kind-${row.value.id}`)
const nameId = computed(() => `name-${row.value.id}`)

function onKindChange(event: Event) {
  const kind = (event.target as HTMLSelectElement).value as ComponentKind
  const defaultName = COMPONENT_KINDS[kind].name
  row.value = {
    ...row.value,
    kind,
    name: row.value.nameEdited ? row.value.name : defaultName,
  }
}

function onNameInput(event: Event) {
  row.value = { ...row.value, name: (event.target as HTMLInputElement).value, nameEdited: true }
}

function normalizeName() {
  row.value = { ...row.value, name: toComponentName(row.value.name) }
}
</script>

<template>
  <fieldset class="space-y-3 rounded-lg border p-4">
    <legend class="px-1 text-sm font-medium">
      {{ t('newProject.components.rowTitle', { number: props.index + 1 }) }}
    </legend>

    <div class="grid gap-3 sm:grid-cols-2">
      <div class="space-y-2">
        <Label :for="kindId">{{ t('newProject.components.kindLabel') }}</Label>
        <select
          :id="kindId"
          :value="row.kind"
          class="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          @change="onKindChange"
        >
          <option v-for="kind in componentKinds" :key="kind" :value="kind">
            {{ t(`componentKinds.${kind}`) }}
          </option>
        </select>
      </div>
      <div class="space-y-2">
        <Label :for="nameId">{{ t('newProject.components.nameLabel') }}</Label>
        <Input
          :id="nameId"
          :model-value="row.name"
          maxlength="64"
          :placeholder="t('newProject.components.namePlaceholder')"
          :aria-invalid="Boolean(props.error)"
          @input="onNameInput"
          @blur="normalizeName"
        />
        <p class="text-xs text-muted-foreground">
          {{ t('newProject.components.nameHelp', { file: `${row.name || '…'}.html` }) }}
        </p>
      </div>
    </div>

    <ImageDropzone
      compact
      @selected="row = { ...row, file: $event }"
      @invalid="emit('invalid', $event)"
    />

    <div class="flex items-center justify-between gap-3">
      <p v-if="props.error" class="text-sm text-destructive" role="alert">{{ props.error }}</p>
      <Button
        v-if="props.removable"
        type="button"
        variant="ghost"
        size="sm"
        class="ml-auto"
        @click="emit('remove')"
      >
        {{ t('newProject.components.remove') }}
      </Button>
    </div>
  </fieldset>
</template>
