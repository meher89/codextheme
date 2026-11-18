import { describe, expect, it } from 'vitest'
import {
  MAX_UPLOAD_BYTES,
  createProjectBodySchema,
  normalizedHeight,
} from '../../shared/utils/upload'

const validBody = {
  name: 'Boutique',
  contentType: 'image/png',
  size: 1000,
  retentionConsent: false,
}

describe('règles d’import (partagées navigateur / serveur)', () => {
  it('ramène les images larges à 1 920 px de large', () => {
    expect(normalizedHeight(3840, 2000)).toBe(1000)
    expect(normalizedHeight(1200, 5000)).toBe(5000)
  })

  it('accepte une demande conforme', () => {
    expect(createProjectBodySchema.safeParse(validBody).success).toBe(true)
  })

  it.each([
    ['un fichier de plus de 10 Mo', { size: MAX_UPLOAD_BYTES + 1 }],
    ['un type non autorisé', { contentType: 'image/svg+xml' }],
    ['un nom vide', { name: '' }],
  ])('refuse %s', (_label, override) => {
    expect(createProjectBodySchema.safeParse({ ...validBody, ...override }).success).toBe(false)
  })

  it('ignore les champs inconnus (ils ne sont jamais transmis à la base)', () => {
    const parsed = createProjectBodySchema.parse({ ...validBody, userId: 'pirate' })
    expect(parsed).not.toHaveProperty('userId')
  })
})
