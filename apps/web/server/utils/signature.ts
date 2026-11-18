import { createHmac, randomUUID, timingSafeEqual } from 'node:crypto'

// Signature HMAC-SHA256 des appels internes web <-> worker.
// Chaîne signée : "<horodatage>.<nonce>.<corps brut>". Le même algorithme existe côté Python.
export const SIGNATURE_HEADERS = {
  timestamp: 'x-signature-timestamp',
  nonce: 'x-signature-nonce',
  signature: 'x-signature',
} as const

export const SIGNATURE_MAX_AGE_SECONDS = 300

export function computeSignature(
  secret: string,
  timestamp: string,
  nonce: string,
  body: string,
): string {
  return createHmac('sha256', secret).update(`${timestamp}.${nonce}.${body}`).digest('hex')
}

export function signBody(
  secret: string,
  body: string,
  now: Date = new Date(),
): Record<string, string> {
  const timestamp = Math.floor(now.getTime() / 1000).toString()
  const nonce = randomUUID()
  return {
    [SIGNATURE_HEADERS.timestamp]: timestamp,
    [SIGNATURE_HEADERS.nonce]: nonce,
    [SIGNATURE_HEADERS.signature]: computeSignature(secret, timestamp, nonce, body),
  }
}

export type SignatureCheck = { valid: true; nonce: string } | { valid: false; reason: string }

// Vérifie la signature et la fraîcheur. Le contrôle du nonce déjà vu (rejeu) est fait en base.
export function verifySignature(
  secret: string,
  headers: { timestamp?: string; nonce?: string; signature?: string },
  body: string,
  now: Date = new Date(),
): SignatureCheck {
  const { timestamp, nonce, signature } = headers
  if (!timestamp || !nonce || !signature) return { valid: false, reason: 'missing_headers' }

  const ageSeconds = Math.abs(Math.floor(now.getTime() / 1000) - Number(timestamp))
  if (!Number.isFinite(ageSeconds) || ageSeconds > SIGNATURE_MAX_AGE_SECONDS) {
    return { valid: false, reason: 'expired' }
  }

  const expected = Buffer.from(computeSignature(secret, timestamp, nonce, body), 'hex')
  const received = Buffer.from(signature, 'hex')
  if (expected.length !== received.length || !timingSafeEqual(expected, received)) {
    return { valid: false, reason: 'bad_signature' }
  }
  return { valid: true, nonce }
}
