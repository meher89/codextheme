// Génère les types depuis les schémas JSON (source unique de vérité) :
//   ir.schema.json     → src/generated/ir.ts     + apps/worker/app/models/ir.py
//   worker.schema.json → src/generated/worker.ts + apps/worker/app/models/worker.py
// Lancer depuis la racine : pnpm schema:gen
import { execFileSync } from 'node:child_process'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { basename, dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import $RefParser from '@apidevtools/json-schema-ref-parser'
import { jsonSchemaToZod } from 'json-schema-to-zod'
import prettier from 'prettier'

const packageDir = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const repoDir = resolve(packageDir, '../..')

const TARGETS = [
  { schema: 'ir.schema.json', zod: 'src/generated/ir.ts', python: 'ir.py' },
  { schema: 'worker.schema.json', zod: 'src/generated/worker.ts', python: 'worker.py' },
]
const PYTHON_MODELS_DIR = resolve(repoDir, 'apps/worker/app/models')
const DATAMODEL_CODEGEN = 'datamodel-code-generator==0.97.0'

const header = (schemaFile, comment) =>
  `${comment} Fichier généré par \`pnpm schema:gen\` depuis ${schemaFile}. Ne pas modifier.`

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

async function generateZod(schemaFile, outputFile) {
  const schema = JSON.parse(readFileSync(resolve(packageDir, schemaFile), 'utf8'))
  const { $defs: defs, ...root } = schema
  const parts = []
  for (const [name, def] of Object.entries(defs)) {
    parts.push(await toZod(def, defs, name))
  }
  parts.push(await toZod(root, defs, root.title))

  const output = resolve(packageDir, outputFile)
  const source = `${header(schemaFile, '//')}\nimport { z } from 'zod'\n\n${parts.join('\n')}`
  const config = await prettier.resolveConfig(output)
  mkdirSync(dirname(output), { recursive: true })
  writeFileSync(output, await prettier.format(source, { ...config, parser: 'typescript' }))
  console.log(`✔ Zod / TypeScript → ${output}`)
}

function generatePydantic(schemaFile, outputFile) {
  const output = resolve(PYTHON_MODELS_DIR, outputFile)
  mkdirSync(dirname(output), { recursive: true })
  const args = [
    '--from',
    DATAMODEL_CODEGEN,
    '--with',
    'ruff',
    'datamodel-codegen',
    '--input',
    resolve(packageDir, schemaFile),
    '--input-file-type',
    'jsonschema',
    '--output',
    output,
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
    header(basename(schemaFile), '#'),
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
  console.log(`✔ Pydantic → ${output}`)
}

for (const target of TARGETS) {
  await generateZod(target.schema, target.zod)
  generatePydantic(target.schema, target.python)
}
