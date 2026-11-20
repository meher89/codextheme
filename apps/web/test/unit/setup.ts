import { afterAll, vi } from 'vitest'
import { closeDb, useDb } from '../../server/utils/db'
import type { ServerEnv } from '../../server/utils/env'
import { useLogger } from '../../server/utils/logger'
import { compositeKeyOf, projectDirOf } from '../../server/utils/manifest'
import { isKeyOwnedBy } from '../../server/utils/s3'
import { loadRootEnv, requireEnv } from '../env'

// Hors de Nuxt, les fonctions auto-importées du dossier server/ n'existent pas :
// on les déclare ici, avec une configuration de test qui pointe vers la base app_test.
loadRootEnv()

export const testEnv: ServerEnv = {
  DATABASE_URL: requireEnv('DATABASE_URL_TEST'),
  BETTER_AUTH_SECRET: 'test-better-auth-secret-0123456789-abcdef',
  BETTER_AUTH_URL: 'http://web.test',
  GOOGLE_CLIENT_ID: 'test.apps.googleusercontent.com',
  GOOGLE_CLIENT_SECRET: 'test',
  TURNSTILE_SECRET_KEY: 'test',
  FREE_PAGES_PER_MONTH: 10,
  S3_ENDPOINT: 'http://s3.test',
  S3_REGION: 'us-east-1',
  S3_BUCKET: 'test-bucket',
  S3_ACCESS_KEY: 'test',
  S3_SECRET_KEY: 'test',
  WORKER_URL: 'http://worker.test',
  WEB_URL: 'http://web.test',
  INTERNAL_CALLBACK_SECRET: 'test-secret-0123456789-0123456789-abcdef',
}

vi.stubGlobal('useServerEnv', () => testEnv)
vi.stubGlobal('useDb', useDb)
vi.stubGlobal('isKeyOwnedBy', isKeyOwnedBy)
vi.stubGlobal('useLogger', useLogger)
vi.stubGlobal('projectDirOf', projectDirOf)
vi.stubGlobal('compositeKeyOf', compositeKeyOf)

afterAll(closeDb)
