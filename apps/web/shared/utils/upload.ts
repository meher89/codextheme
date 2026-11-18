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

export const createProjectBodySchema = z.object({
  name: z.string().trim().min(1).max(120),
  contentType: z.enum(imageContentTypes),
  size: z.number().int().positive().max(MAX_UPLOAD_BYTES),
  retentionConsent: z.boolean(),
})

export type CreateProjectBody = z.infer<typeof createProjectBodySchema>

// Hauteur après redimensionnement à 1 920 px de large au plus : doit rester ≤ 6 000 px.
export function normalizedHeight(width: number, height: number): number {
  const scale = width > MAX_NORMALIZED_WIDTH ? MAX_NORMALIZED_WIDTH / width : 1
  return Math.round(height * scale)
}
