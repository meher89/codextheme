import type { SectionCategory } from '@codextheme/schema'

// Couleur de chaque catégorie de section, sur l'image et dans la liste (mêmes teintes que
// l'aperçu du prototype spike/). Les catégories absentes utilisent la couleur par défaut.
const COLORS: Partial<Record<SectionCategory, string>> = {
  header: '#2563eb',
  footer: '#475569',
  hero: '#db2777',
  banner: '#ea580c',
  'product-card': '#16a34a',
  'product-list': '#059669',
  'product-details': '#0d9488',
  'product-gallery': '#0891b2',
  cart: '#ca8a04',
  modal: '#9333ea',
}
const DEFAULT_COLOR = '#dc2626'

export function sectionColor(category: SectionCategory): string {
  return COLORS[category] ?? DEFAULT_COLOR
}
