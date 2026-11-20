// Lignes du formulaire « composants séparés » : une image par composant (SPEC § 2, étape 1).
export interface ComponentRow {
  id: string
  kind: ComponentKind
  name: string
  file: File | null
  // Le client a modifié le nom lui-même : on ne le remplace plus quand il change de type.
  nameEdited: boolean
}

export type ComponentRowError = 'missingFile' | 'missingName' | 'invalidName' | 'duplicateName'

let nextId = 0

export function newComponentRow(kind: ComponentKind = 'header'): ComponentRow {
  nextId += 1
  return {
    id: `row-${nextId}`,
    kind,
    name: COMPONENT_KINDS[kind].name,
    file: null,
    nameEdited: false,
  }
}

// Prochain type proposé quand on ajoute une ligne : le premier pas encore utilisé.
export function nextSuggestedKind(rows: ComponentRow[]): ComponentKind {
  const used = new Set(rows.map((row) => row.kind))
  return componentKinds.find((kind) => kind !== 'other' && !used.has(kind)) ?? 'other'
}

// Erreur de chaque ligne (null si la ligne est valide), dans l'ordre des lignes.
export function componentRowErrors(rows: ComponentRow[]): (ComponentRowError | null)[] {
  const counts = new Map<string, number>()
  for (const row of rows) counts.set(row.name, (counts.get(row.name) ?? 0) + 1)
  return rows.map((row) => {
    if (!row.name) return 'missingName'
    if (!COMPONENT_NAME_PATTERN.test(row.name)) return 'invalidName'
    if ((counts.get(row.name) ?? 0) > 1) return 'duplicateName'
    if (!row.file) return 'missingFile'
    return null
  })
}
