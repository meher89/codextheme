// Génère les types depuis ir.schema.json (source unique de vérité) :
//   - TypeScript + Zod : packages/schema/src/generated/zod.ts
//   - Pydantic         : apps/worker/app/models/ir.py
// Lancer depuis la racine : pnpm schema:gen
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import $RefParser from '@apidevtools/json-schema-ref-parser'
import { jsonSchemaToZod } from 'json-schema-to-zod'
import prettier from 'prettier'

const packageDir = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repoDir = resolve(packageDir, '../..')
const schemaPath = resolve(packageDir, 'ir.schema.json')
const zodOutput = resolve(packageDir, 'src/generated/zod.ts')
const pydanticOutput = resolve(repoDir, 'apps/worker/app/models/ir.py')

const HEADER = '// Fichier généré par `pnpm schema:gen` depuis ir.schema.json. Ne pas modifier.\n'
const DATAMODEL_CODEGEN = 'datamodel-code-generator==0.97.0'

const lowerFirst = (name) => name.charAt(0).toLowerCase() + name.slice(1)

// json-schema-to-zod ne résout pas les $ref : on « déréférence » d'abord chaque schéma.
async function toZod(schema, defs, typeName) {
  const resolved = await $RefParser.dereference(structuredClone({ ...schema, $defs: defs }))
  delete resolved.$defs
  delete resolved.$schema
  const code = jsonSchemaToZod(resolved, {
    name: `${lowerFirst(typeName)}Schema`,
    module: 'esm',
    type: typeName,
  })
  return code.replace(/^import \{ z \} from "zod"\n*/m, '')
}

async function generateZod(schema) {
  const { $defs: defs, ...root } = schema
  const parts = []
  for (const [name, def] of Object.entries(defs)) {
    parts.push(await toZod(def, defs, name))
  }
  parts.push(await toZod(root, defs, root.title))

  const source = `${HEADER}import { z } from 'zod'\n\n${parts.join('\n')}`
  const config = await prettier.resolveConfig(zodOutput)
  const formatted = await prettier.format(source, { ...config, parser: 'typescript' })
  mkdirSync(dirname(zodOutput), { recursive: true })
  writeFileSync(zodOutput, formatted)
  console.log(`✔ Zod / TypeScript → ${zodOutput}`)
}

function generatePydantic() {
  mkdirSync(dirname(pydanticOutput), { recursive: true })
  const args = [
    '--from',
    DATAMODEL_CODEGEN,
    '--with',
    'ruff',
    'datamodel-codegen',
    '--input',
    schemaPath,
    '--input-file-type',
    'jsonschema',
    '--output',
    pydanticOutput,
    '--output-model-type',
    'pydantic_v2.BaseModel',
    '--target-python-version',
    '3.12',
    '--use-standard-collections',
    '--use-union-operator',
    '--field-constraints',
    '--enum-field-as-literal',
    'all',
    '--use-title-as-name',
    '--collapse-root-models',
    '--extra-fields',
    'forbid',
    '--use-double-quotes',
    '--disable-timestamp',
    '--formatters',
    'ruff-format',
    '--custom-file-header',
    '# Fichier généré par `pnpm schema:gen` depuis ir.schema.json. Ne pas modifier.',
  ]
  try {
    execFileSync('uvx', args, { stdio: 'inherit' })
  } catch (error) {
    if (error.code === 'ENOENT') {
      console.error('✘ `uvx` est introuvable. Installez uv : https://docs.astral.sh/uv/')
    } else {
      console.error('✘ La génération Pydantic a échoué (voir le message ci-dessus).')
    }
    process.exit(1)
  }
  console.log(`✔ Pydantic → ${pydanticOutput}`)
}

const schema = JSON.parse(readFileSync(schemaPath, 'utf8'))
await generateZod(schema)
generatePydantic()
