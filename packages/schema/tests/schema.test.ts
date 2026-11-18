import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { IR_VERSION, irDocumentSchema, sectionSchema } from '../src'

// Ces mêmes exemples sont validés côté Python (apps/worker/tests) :
// TS et Python doivent accepter et refuser exactement les mêmes documents.
const examplesDir = join(import.meta.dirname, '..', 'examples')

function loadExamples(kind: 'valid' | 'invalid'): [string, unknown][] {
  const dir = join(examplesDir, kind)
  return readdirSync(dir)
    .filter((file) => file.endsWith('.json'))
    .map((file) => [file, JSON.parse(readFileSync(join(dir, file), 'utf8'))])
}

describe('ir.schema.json (Zod généré)', () => {
  it.each(loadExamples('valid'))('accepte %s', (_file, document) => {
    const result = irDocumentSchema.safeParse(document)
    expect(result.error?.issues).toBeUndefined()
  })

  it.each(loadExamples('invalid'))('refuse %s', (_file, document) => {
    expect(irDocumentSchema.safeParse(document).success).toBe(false)
  })

  it('expose la version du schéma', () => {
    expect(IR_VERSION).toBe('0.1.0')
  })

  it('valide une section seule (utile pour l’éditeur de zones)', () => {
    const section = {
      id: 'zone-1',
      name: 'product-card',
      category: 'product-card',
      bbox: { x: 10, y: 20, width: 300, height: 400 },
      confidence: 1,
      source: 'user',
      children: [],
    }
    expect(sectionSchema.parse(section)).toEqual(section)
  })
})
