import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const ROOT_ENV_FILE = fileURLToPath(new URL('../../../.env', import.meta.url))

// Charge le .env racine (s'il existe) sans écraser les variables déjà définies.
export function loadRootEnv(): void {
  if (existsSync(ROOT_ENV_FILE)) process.loadEnvFile(ROOT_ENV_FILE)
}

export function requireEnv(name: string): string {
  const value = process.env[name]
  if (!value) throw new Error(`${name} manquant : copiez .env.example vers .env (voir README)`)
  return value
}
