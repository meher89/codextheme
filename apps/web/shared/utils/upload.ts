import type { SectionCategory } from '@codextheme/schema'
import { z } from 'zod'

// Règles d'import partagées par le navigateur et le serveur (SPEC § 2, étape 1).
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024
export const MAX_NORMALIZED_WIDTH = 1920
export const MAX_NORMALIZED_HEIGHT = 6000

export const IMAGE_EXTENSIONS = {
  'image/png': 'png',
  'image/jpeg': 'jpg',
  'image/webp': 'webp',
} as const

export type ImageContentType = keyof typeof IMAGE_EXTENSIONS

export const imageContentTypes = Object.keys(IMAGE_EXTENSIONS) as [
  ImageContentType,
  ...ImageContentType[],
]

// Mode « composants séparés » : type de chaque image, catégorie de l'IR correspondante et nom
// de fichier proposé (components/<nom>.html). « other » : le client donne le nom.
export const COMPONENT_KINDS = {
  header: { category: 'header', name: 'header' },
  footer: { category: 'footer', name: 'footer' },
  hero: { category: 'hero', name: 'hero' },
  cart: { category: 'cart', name: 'cart' },
  'product-card': { category: 'product-card', name: 'product-card' },
  'product-details': { category: 'product-details', name: 'product-details' },
  'product-list': { category: 'product-list', name: 'product-list' },
  carousel: { category: 'banner', name: 'carousel' },
  'user-profile': { category: 'custom', name: 'user-profile' },
  'address-form': { category: 'form', name: 'address-form' },
  login: { category: 'auth', name: 'login' },
  breadcrumb: { category: 'breadcrumb', name: 'breadcrumb-nav' },
  modal: { category: 'modal', name: 'modal-window' },
  other: { category: 'custom', name: '' },
} as const satisfies Record<string, { category: SectionCategory; name: string }>

export type ComponentKind = keyof typeof COMPONENT_KINDS
export const componentKinds = Object.keys(COMPONENT_KINDS) as [ComponentKind, ...ComponentKind[]]
export const MAX_COMPONENT_IMAGES = 12
// Nom de fichier : kebab-case, comme les noms de sections de l'IR.
export const COMPONENT_NAME_PATTERN = /^[a-z][a-z0-9]*(-[a-z0-9]+)*$/

const imageFileSchema = z.object({
  contentType: z.enum(imageContentTypes),
  size: z.number().int().positive().max(MAX_UPLOAD_BYTES),
})

const componentImageSchema = imageFileSchema.extend({
  kind: z.enum(componentKinds),
  name: z.string().trim().max(64).regex(COMPONENT_NAME_PATTERN),
})

const commonFields = {
  name: z.string().trim().min(1).max(120),
  retentionConsent: z.boolean(),
}

export const createProjectBodySchema = z.discriminatedUnion('mode', [
  z.object({ mode: z.literal('page'), ...commonFields, ...imageFileSchema.shape }),
  z.object({
    mode: z.literal('components'),
    ...commonFields,
    images: z
      .array(componentImageSchema)
      .min(1)
      .max(MAX_COMPONENT_IMAGES)
      .refine((images) => new Set(images.map((i) => i.name)).size === images.length, {
        message: 'Deux composants ne peuvent pas avoir le même nom',
      }),
  }),
])

export type CreateProjectBody = z.infer<typeof createProjectBodySchema>

// Accents séparés de leur lettre par normalize('NFD').
const DIACRITICS = /[\u0300-\u036f]/g

// Transforme un libellé libre (« Bloc Témoignages ») en nom de fichier (« bloc-temoignages »).
export function toComponentName(label: string): string {
  return label
    .normalize('NFD')
    .replace(DIACRITICS, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^[^a-z]+/, '')
    .replace(/-+$/g, '')
    .slice(0, 64)
}

// Hauteur après redimensionnement à 1 920 px de large au plus : doit rester ≤ 6 000 px.
export function normalizedHeight(width: number, height: number): number {
  const scale = width > MAX_NORMALIZED_WIDTH ? MAX_NORMALIZED_WIDTH / width : 1
  return Math.round(height * scale)
}
