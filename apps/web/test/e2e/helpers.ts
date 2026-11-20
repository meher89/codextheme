import { createHmac, randomBytes, randomUUID } from 'node:crypto'
import pg from 'pg'
import { loadRootEnv, requireEnv } from '../env'

// Les tests e2e visent l'application lancée par `pnpm dev` (même base que l'application).
// Ils créent leurs propres utilisateurs et les suppriment à la fin.
loadRootEnv()

export const BASE_URL = process.env.E2E_BASE_URL ?? requireEnv('WEB_URL')
export const WORKER_URL = requireEnv('WORKER_URL')
const AUTH_SECRET = requireEnv('BETTER_AUTH_SECRET')
const CALLBACK_SECRET = requireEnv('INTERNAL_CALLBACK_SECRET')
// Jeton de test officiel de Cloudflare : accepté avec la clé secrète de test du .env.example.
export const TEST_CAPTCHA = 'XXXX.DUMMY.TOKEN.XXXX'

// PNG 1×1 valide.
export const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64',
)

export const db = new pg.Pool({ connectionString: requireEnv('DATABASE_URL'), max: 2 })

export async function assertStackIsRunning(): Promise<void> {
  const targets = [`${BASE_URL}/`, `${WORKER_URL}/health`]
  for (const target of targets) {
    const reachable = await fetch(target).then(
      (response) => response.ok,
      () => false,
    )
    if (!reachable) throw new Error(`${target} injoignable : lancez d'abord \`pnpm dev\``)
  }
}

// Même format que le cookie signé de Better Auth : "<jeton>.<HMAC-SHA256 en base64>", encodé URL.
function signSessionCookie(token: string): string {
  const signature = createHmac('sha256', AUTH_SECRET).update(token).digest('base64')
  return encodeURIComponent(`${token}.${signature}`)
}

export interface TestUser {
  id: string
  cookie: string
}

const createdUserIds: string[] = []

export async function createUser(): Promise<TestUser> {
  const id = `e2e-${randomUUID()}`
  const token = randomBytes(24).toString('base64url')
  await db.query(
    `INSERT INTO "user" (id, name, email, email_verified) VALUES ($1, 'E2E', $2, true)`,
    [id, `${id}@example.invalid`],
  )
  await db.query(
    `INSERT INTO session (id, token, user_id, expires_at, updated_at)
     VALUES ($1, $2, $3, now() + interval '1 hour', now())`,
    [randomUUID(), token, id],
  )
  createdUserIds.push(id)
  return { id, cookie: `better-auth.session_token=${signSessionCookie(token)}` }
}

export async function cleanup(): Promise<void> {
  await db.query(`DELETE FROM "user" WHERE id = ANY($1)`, [createdUserIds.splice(0)])
  await db.end()
}

export function api(user: TestUser, path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { cookie: user.cookie, 'content-type': 'application/json', ...init.headers },
  })
}

export interface CreatedProject {
  projectId: string
  upload: { url: string; headers: Record<string, string> }
}

export async function createProject(user: TestUser, size = PNG.length): Promise<CreatedProject> {
  const response = await api(user, '/api/projects', {
    method: 'POST',
    body: JSON.stringify({
      mode: 'page',
      name: 'E2E',
      contentType: 'image/png',
      size,
      retentionConsent: true,
    }),
  })
  if (response.status !== 201) throw new Error(`création du projet : ${response.status}`)
  return (await response.json()) as CreatedProject
}

export function putImage(url: string, body: Buffer, contentType = 'image/png') {
  return fetch(url, {
    method: 'PUT',
    headers: { 'Content-Type': contentType },
    body: new Uint8Array(body),
  })
}

interface CallbackOptions {
  secret?: string
  nonce?: string
  timestamp?: string
}

export function sendCallback(body: string, options: CallbackOptions = {}): Promise<Response> {
  const timestamp = options.timestamp ?? Math.floor(Date.now() / 1000).toString()
  const nonce = options.nonce ?? randomUUID()
  const signature = createHmac('sha256', options.secret ?? CALLBACK_SECRET)
    .update(`${timestamp}.${nonce}.${body}`)
    .digest('hex')
  return fetch(`${BASE_URL}/api/internal/jobs/callback`, {
    method: 'POST',
    body,
    headers: {
      'content-type': 'application/json',
      'x-signature-timestamp': timestamp,
      'x-signature-nonce': nonce,
      'x-signature': signature,
    },
  })
}
