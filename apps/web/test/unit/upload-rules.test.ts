import { describe, expect, it } from 'vitest'
import {
  MAX_UPLOAD_BYTES,
  createProjectBodySchema,
  normalizedHeight,
  toComponentName,
} from '../../shared/utils/upload'

const validBody = {
  mode: 'page',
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

describe('mode composants séparés', () => {
  const image = { kind: 'header', name: 'header', contentType: 'image/png', size: 1000 }
  const body = { mode: 'components', name: 'Boutique', retentionConsent: false, images: [image] }

  it('accepte une image par composant', () => {
    expect(createProjectBodySchema.safeParse(body).success).toBe(true)
  })

  it.each([
    [
      'plus de 12 images',
      { images: Array.from({ length: 13 }, (_, i) => ({ ...image, name: `c${i}` })) },
    ],
    ['deux noms identiques', { images: [image, image] }],
    ['un nom de fichier invalide', { images: [{ ...image, name: 'Mon Header' }] }],
    ['un type inconnu', { images: [{ ...image, kind: 'navbar' }] }],
    ['aucune image', { images: [] }],
  ])('refuse %s', (_label, override) => {
    expect(createProjectBodySchema.safeParse({ ...body, ...override }).success).toBe(false)
  })

  it('transforme un libellé libre en nom de fichier', () => {
    expect(toComponentName('  Bloc Témoignages ! ')).toBe('bloc-temoignages')
    expect(toComponentName('2 colonnes')).toBe('colonnes')
  })
})
