import { defineConfig } from 'drizzle-kit'
import { existsSync } from 'node:fs'
import { loadEnvFile } from 'node:process'

// drizzle-kit est lancé hors de Nuxt : on charge le .env racine s'il existe
// (en CI, les variables sont fournies directement).
const rootEnv = '../../.env'
if (existsSync(rootEnv)) loadEnvFile(rootEnv)

export default defineConfig({
  dialect: 'postgresql',
  schema: './server/db/schema.ts',
  out: './server/db/migrations',
  dbCredentials: {
    url: process.env.DATABASE_URL ?? '',
  },
  strict: true,
  verbose: true,
})
