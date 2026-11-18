# @codextheme/schema — le format central (IR)

`ir.schema.json` est la **seule source de vérité** du format échangé entre l'application web et le worker.
On ne modifie jamais les types à la main : on modifie le schéma, puis on régénère.

## Modifier le schéma

1. Éditer `ir.schema.json`.
2. Si le changement casse les documents existants : changer `irVersion` et prévoir une migration.
3. Lancer depuis la racine : `pnpm schema:gen` (nécessite [uv](https://docs.astral.sh/uv/)).
4. Ajouter un exemple dans `examples/valid/` ou `examples/invalid/` pour la nouvelle règle.
5. Lancer `pnpm test` : TypeScript et Python doivent accepter et refuser les mêmes exemples.

## Fichiers générés (ne pas modifier)

| Fichier | Contenu |
|---|---|
| `src/generated/zod.ts` | Schémas Zod + types TypeScript (`IrDocument`, `Section`, …) |
| `apps/worker/app/models/ir.py` | Modèles Pydantic v2 |

## Utilisation côté web

```ts
import { irDocumentSchema, type IrDocument } from '@codextheme/schema'

const ir: IrDocument = irDocumentSchema.parse(json)
```

## Limites connues

- Le schéma ne peut pas vérifier qu'un rectangle reste **dans** l'image : ce contrôle est fait dans le code.
- `json-schema-to-zod` ne résout pas les `$ref` : le script de génération « déréférence » le schéma avant la conversion.
- Version 0.1.0 provisoire : elle sera ajustée avec les résultats de la phase 0 (prototype IA).
