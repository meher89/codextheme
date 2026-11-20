import { describe, expect, it } from 'vitest'
import {
  componentRowErrors,
  newComponentRow,
  nextSuggestedKind,
  type ComponentRow,
} from '~/utils/componentRows'

const file = new File(['x'], 'capture.png', { type: 'image/png' })
const row = (overrides: Partial<ComponentRow>): ComponentRow => ({
  ...newComponentRow('header'),
  file,
  ...overrides,
})

describe('lignes du mode composants séparés', () => {
  it('propose le nom de fichier du type choisi', () => {
    expect(newComponentRow('carousel').name).toBe('carousel')
    expect(newComponentRow('other').name).toBe('')
  })

  it('propose ensuite un type pas encore utilisé', () => {
    expect(nextSuggestedKind([newComponentRow('header')])).toBe('footer')
  })

  it('signale image manquante, nom absent, invalide ou en double', () => {
    const errors = componentRowErrors([
      row({ file: null }),
      row({ name: '' }),
      row({ name: 'Mon Bloc' }),
      row({ name: 'avis' }),
      row({ name: 'avis' }),
      row({ name: 'footer' }),
    ])
    expect(errors).toEqual([
      'missingFile',
      'missingName',
      'invalidName',
      'duplicateName',
      'duplicateName',
      null,
    ])
  })
})
