import { describe, expect, it } from 'vitest'
import { sectionColor } from '~/utils/sectionColors'

describe('sectionColor', () => {
  it('donne une couleur propre aux catégories prioritaires', () => {
    expect(sectionColor('header')).toBe('#2563eb')
    expect(sectionColor('product-list')).not.toBe(sectionColor('header'))
  })

  it('utilise une couleur par défaut pour les autres catégories', () => {
    expect(sectionColor('custom')).toBe(sectionColor('auth'))
  })
})
