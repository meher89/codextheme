import { describe, expect, it } from 'vitest'
import {
  SIGNATURE_HEADERS,
  computeSignature,
  signBody,
  verifySignature,
} from '../../server/utils/signature'

const SECRET = 'test-secret-0123456789-0123456789-abcdef'
const BODY = '{"jobId":"é"}'
const NOW = new Date(1_700_000_000_000)

function headersOf(signed: Record<string, string>) {
  return {
    timestamp: signed[SIGNATURE_HEADERS.timestamp],
    nonce: signed[SIGNATURE_HEADERS.nonce],
    signature: signed[SIGNATURE_HEADERS.signature],
  }
}

describe('signature des appels internes', () => {
  it('produit la même signature que le worker Python', () => {
    // Même vecteur que apps/worker/tests/test_signature.py.
    const nonce = '11111111-2222-3333-4444-555555555555'
    expect(computeSignature(SECRET, '1700000000', nonce, BODY)).toBe(
      '6044102760c1d1a269563f8169bed7150918a3d88b600927e01e7877f366f562',
    )
  })

  it('accepte un corps signé avec le bon secret', () => {
    const check = verifySignature(SECRET, headersOf(signBody(SECRET, BODY, NOW)), BODY, NOW)
    expect(check.valid).toBe(true)
  })

  it('refuse un corps modifié', () => {
    const check = verifySignature(SECRET, headersOf(signBody(SECRET, BODY, NOW)), '{}', NOW)
    expect(check).toEqual({ valid: false, reason: 'bad_signature' })
  })

  it('refuse un autre secret', () => {
    const headers = headersOf(signBody('autre-secret-0123456789-0123456789', BODY, NOW))
    expect(verifySignature(SECRET, headers, BODY, NOW)).toEqual({
      valid: false,
      reason: 'bad_signature',
    })
  })

  it('refuse une signature de plus de 5 minutes', () => {
    const later = new Date(NOW.getTime() + 301_000)
    const check = verifySignature(SECRET, headersOf(signBody(SECRET, BODY, NOW)), BODY, later)
    expect(check).toEqual({ valid: false, reason: 'expired' })
  })

  it('refuse une requête sans en-têtes de signature', () => {
    expect(verifySignature(SECRET, {}, BODY, NOW)).toEqual({
      valid: false,
      reason: 'missing_headers',
    })
  })

  it('refuse une signature mal formée sans planter', () => {
    const headers = { ...headersOf(signBody(SECRET, BODY, NOW)), signature: 'zz' }
    expect(verifySignature(SECRET, headers, BODY, NOW).valid).toBe(false)
  })
})
