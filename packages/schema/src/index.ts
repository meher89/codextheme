import schema from '../ir.schema.json' with { type: 'json' }

export * from './generated/zod'

export const IR_VERSION = schema.properties.irVersion.const

export const PRIORITY_CATEGORIES = [
  'header',
  'footer',
  'hero',
  'product-card',
  'product-list',
  'cart',
  'modal',
] as const
