// Fichier généré par `pnpm schema:gen` depuis ir.schema.json. Ne pas modifier.
import { z } from 'zod'

export const boundingBoxSchema = z
  .object({
    x: z.number().int().gte(0),
    y: z.number().int().gte(0),
    width: z.number().int().gte(1),
    height: z.number().int().gte(1),
  })
  .strict()
  .describe(
    "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
  )
export type BoundingBox = z.infer<typeof boundingBoxSchema>

export const imageInfoSchema = z
  .object({
    width: z.number().int().gte(1).lte(1920),
    height: z.number().int().gte(1).lte(6000),
    originalWidth: z.number().int().gte(1),
    originalHeight: z.number().int().gte(1),
  })
  .strict()
  .describe(
    "Dimensions de l'image normalisée (utilisée pour les coordonnées) et de l'image d'origine.",
  )
export type ImageInfo = z.infer<typeof imageInfoSchema>

export const sectionCategorySchema = z
  .enum([
    'header',
    'footer',
    'sidebar',
    'breadcrumb',
    'hero',
    'banner',
    'product-card',
    'product-list',
    'product-details',
    'product-gallery',
    'cart',
    'modal',
    'form',
    'button',
    'auth',
    'custom',
  ])
  .describe(
    "Catégorie d'une section. Prioritaires dans le MVP : header, footer, hero, product-card, product-list, cart, modal.",
  )
export type SectionCategory = z.infer<typeof sectionCategorySchema>

export const sectionSourceSchema = z
  .enum(['ai', 'user'])
  .describe("Origine de la zone : détectée par l'IA ou dessinée / modifiée par l'utilisateur.")
export type SectionSource = z.infer<typeof sectionSourceSchema>

export const elementTypeSchema = z.enum([
  'logo',
  'menu',
  'link',
  'button',
  'image',
  'icon',
  'heading',
  'text',
  'price',
  'input',
  'form',
  'list',
  'other',
])
export type ElementType = z.infer<typeof elementTypeSchema>

export const elementSchema = z
  .object({
    type: z.enum([
      'logo',
      'menu',
      'link',
      'button',
      'image',
      'icon',
      'heading',
      'text',
      'price',
      'input',
      'form',
      'list',
      'other',
    ]),
    bbox: z
      .object({
        x: z.number().int().gte(0),
        y: z.number().int().gte(0),
        width: z.number().int().gte(1),
        height: z.number().int().gte(1),
      })
      .strict()
      .describe(
        "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
      )
      .optional(),
    text: z.string().max(2000).describe("Texte visible, si l'élément en contient.").optional(),
    label: z
      .string()
      .max(200)
      .describe('Description courte, utile pour le texte alternatif ou ARIA.')
      .optional(),
  })
  .strict()
  .describe("Élément enfant principal d'une section (logo, menu, bouton…).")
export type Element = z.infer<typeof elementSchema>

export const sectionSchema = z
  .object({
    id: z
      .string()
      .regex(new RegExp('^[a-z0-9-]{1,64}$'))
      .describe('Identifiant stable de la section dans le document.'),
    name: z
      .string()
      .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
      .max(64)
      .describe('Nom en kebab-case, utilisé pour les fichiers générés (components/<name>.html).'),
    category: z
      .enum([
        'header',
        'footer',
        'sidebar',
        'breadcrumb',
        'hero',
        'banner',
        'product-card',
        'product-list',
        'product-details',
        'product-gallery',
        'cart',
        'modal',
        'form',
        'button',
        'auth',
        'custom',
      ])
      .describe(
        "Catégorie d'une section. Prioritaires dans le MVP : header, footer, hero, product-card, product-list, cart, modal.",
      ),
    bbox: z
      .object({
        x: z.number().int().gte(0),
        y: z.number().int().gte(0),
        width: z.number().int().gte(1),
        height: z.number().int().gte(1),
      })
      .strict()
      .describe(
        "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
      ),
    confidence: z.number().gte(0).lte(1),
    source: z
      .enum(['ai', 'user'])
      .describe("Origine de la zone : détectée par l'IA ou dessinée / modifiée par l'utilisateur."),
    children: z
      .array(
        z
          .object({
            type: z.enum([
              'logo',
              'menu',
              'link',
              'button',
              'image',
              'icon',
              'heading',
              'text',
              'price',
              'input',
              'form',
              'list',
              'other',
            ]),
            bbox: z
              .object({
                x: z.number().int().gte(0),
                y: z.number().int().gte(0),
                width: z.number().int().gte(1),
                height: z.number().int().gte(1),
              })
              .strict()
              .describe(
                "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
              )
              .optional(),
            text: z
              .string()
              .max(2000)
              .describe("Texte visible, si l'élément en contient.")
              .optional(),
            label: z
              .string()
              .max(200)
              .describe('Description courte, utile pour le texte alternatif ou ARIA.')
              .optional(),
          })
          .strict()
          .describe("Élément enfant principal d'une section (logo, menu, bouton…)."),
      )
      .max(200),
  })
  .strict()
export type Section = z.infer<typeof sectionSchema>

export const colorTokenSchema = z
  .object({
    name: z
      .string()
      .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
      .max(64)
      .describe('Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).'),
    value: z
      .string()
      .regex(new RegExp('^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$'))
      .describe('Couleur hexadécimale (#rrggbb ou #rrggbbaa).'),
  })
  .strict()
export type ColorToken = z.infer<typeof colorTokenSchema>

export const fontTokenSchema = z
  .object({
    name: z
      .string()
      .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
      .max(64)
      .describe('Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).'),
    family: z.string().min(1).max(200),
    weights: z.array(z.number().int().gte(100).lte(900)).max(9).optional(),
  })
  .strict()
export type FontToken = z.infer<typeof fontTokenSchema>

export const fontWeightSchema = z.number().int().gte(100).lte(900)
export type FontWeight = z.infer<typeof fontWeightSchema>

export const sizeTokenSchema = z
  .object({
    name: z
      .string()
      .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
      .max(64)
      .describe('Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).'),
    value: z.number().gte(0).lte(1000),
  })
  .strict()
  .describe('Taille en pixels (taille de texte, espacement, arrondi).')
export type SizeToken = z.infer<typeof sizeTokenSchema>

export const tokenNameSchema = z
  .string()
  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
  .max(64)
  .describe('Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).')
export type TokenName = z.infer<typeof tokenNameSchema>

export const designTokensSchema = z
  .object({
    colors: z
      .array(
        z
          .object({
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
              ),
            value: z
              .string()
              .regex(new RegExp('^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$'))
              .describe('Couleur hexadécimale (#rrggbb ou #rrggbbaa).'),
          })
          .strict(),
      )
      .max(64),
    fonts: z
      .array(
        z
          .object({
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
              ),
            family: z.string().min(1).max(200),
            weights: z.array(z.number().int().gte(100).lte(900)).max(9).optional(),
          })
          .strict(),
      )
      .max(8),
    fontSizes: z
      .array(
        z
          .object({
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
              ),
            value: z.number().gte(0).lte(1000),
          })
          .strict()
          .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
      )
      .max(32),
    spacings: z
      .array(
        z
          .object({
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
              ),
            value: z.number().gte(0).lte(1000),
          })
          .strict()
          .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
      )
      .max(32),
    radii: z
      .array(
        z
          .object({
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
              ),
            value: z.number().gte(0).lte(1000),
          })
          .strict()
          .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
      )
      .max(16),
  })
  .strict()
export type DesignTokens = z.infer<typeof designTokensSchema>

export const irDocumentSchema = z
  .object({
    irVersion: z
      .literal('0.1.0')
      .describe('Version du format. Tout changement de schéma impose une migration.'),
    image: z
      .object({
        width: z.number().int().gte(1).lte(1920),
        height: z.number().int().gte(1).lte(6000),
        originalWidth: z.number().int().gte(1),
        originalHeight: z.number().int().gte(1),
      })
      .strict()
      .describe(
        "Dimensions de l'image normalisée (utilisée pour les coordonnées) et de l'image d'origine.",
      ),
    designTokens: z
      .object({
        colors: z
          .array(
            z
              .object({
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe(
                    'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
                  ),
                value: z
                  .string()
                  .regex(new RegExp('^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$'))
                  .describe('Couleur hexadécimale (#rrggbb ou #rrggbbaa).'),
              })
              .strict(),
          )
          .max(64),
        fonts: z
          .array(
            z
              .object({
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe(
                    'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
                  ),
                family: z.string().min(1).max(200),
                weights: z.array(z.number().int().gte(100).lte(900)).max(9).optional(),
              })
              .strict(),
          )
          .max(8),
        fontSizes: z
          .array(
            z
              .object({
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe(
                    'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
                  ),
                value: z.number().gte(0).lte(1000),
              })
              .strict()
              .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
          )
          .max(32),
        spacings: z
          .array(
            z
              .object({
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe(
                    'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
                  ),
                value: z.number().gte(0).lte(1000),
              })
              .strict()
              .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
          )
          .max(32),
        radii: z
          .array(
            z
              .object({
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe(
                    'Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).',
                  ),
                value: z.number().gte(0).lte(1000),
              })
              .strict()
              .describe('Taille en pixels (taille de texte, espacement, arrondi).'),
          )
          .max(16),
      })
      .strict(),
    sections: z
      .array(
        z
          .object({
            id: z
              .string()
              .regex(new RegExp('^[a-z0-9-]{1,64}$'))
              .describe('Identifiant stable de la section dans le document.'),
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe(
                'Nom en kebab-case, utilisé pour les fichiers générés (components/<name>.html).',
              ),
            category: z
              .enum([
                'header',
                'footer',
                'sidebar',
                'breadcrumb',
                'hero',
                'banner',
                'product-card',
                'product-list',
                'product-details',
                'product-gallery',
                'cart',
                'modal',
                'form',
                'button',
                'auth',
                'custom',
              ])
              .describe(
                "Catégorie d'une section. Prioritaires dans le MVP : header, footer, hero, product-card, product-list, cart, modal.",
              ),
            bbox: z
              .object({
                x: z.number().int().gte(0),
                y: z.number().int().gte(0),
                width: z.number().int().gte(1),
                height: z.number().int().gte(1),
              })
              .strict()
              .describe(
                "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
              ),
            confidence: z.number().gte(0).lte(1),
            source: z
              .enum(['ai', 'user'])
              .describe(
                "Origine de la zone : détectée par l'IA ou dessinée / modifiée par l'utilisateur.",
              ),
            children: z
              .array(
                z
                  .object({
                    type: z.enum([
                      'logo',
                      'menu',
                      'link',
                      'button',
                      'image',
                      'icon',
                      'heading',
                      'text',
                      'price',
                      'input',
                      'form',
                      'list',
                      'other',
                    ]),
                    bbox: z
                      .object({
                        x: z.number().int().gte(0),
                        y: z.number().int().gte(0),
                        width: z.number().int().gte(1),
                        height: z.number().int().gte(1),
                      })
                      .strict()
                      .describe(
                        "Rectangle en pixels de l'image normalisée (après redimensionnement à 1 920 px de large au plus).",
                      )
                      .optional(),
                    text: z
                      .string()
                      .max(2000)
                      .describe("Texte visible, si l'élément en contient.")
                      .optional(),
                    label: z
                      .string()
                      .max(200)
                      .describe('Description courte, utile pour le texte alternatif ou ARIA.')
                      .optional(),
                  })
                  .strict()
                  .describe("Élément enfant principal d'une section (logo, menu, bouton…)."),
              )
              .max(200),
          })
          .strict(),
      )
      .max(100),
  })
  .strict()
  .describe(
    "Format central (IR) : une image d'interface décrite en sections, éléments et design tokens. Seul contrat entre l'application web et le worker. Version provisoire 0.1.0, à ajuster après la phase 0.",
  )
export type IrDocument = z.infer<typeof irDocumentSchema>
