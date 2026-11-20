import { registerEndpoint } from '@nuxt/test-utils/runtime'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { UploadError, checkImageFile, useImageUpload } from '~/composables/useImageUpload'

function fakeFile(type: string, size = 1000): File {
  const file = new File(['x'], 'capture', { type })
  Object.defineProperty(file, 'size', { value: size })
  return file
}

function stubBitmap(width: number, height: number) {
  vi.stubGlobal('createImageBitmap', async () => ({ width, height, close: () => {} }))
}

async function uploadErrorCode(action: Promise<unknown>): Promise<string | undefined> {
  const error = await action.catch((caught: unknown) => caught)
  return error instanceof UploadError ? error.code : undefined
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('checkImageFile (vérifications dans le navigateur)', () => {
  it('accepte une capture conforme et renvoie ses dimensions', async () => {
    stubBitmap(1440, 3000)
    await expect(checkImageFile(fakeFile('image/png'))).resolves.toEqual({
      width: 1440,
      height: 3000,
    })
  })

  it('refuse un type non autorisé', async () => {
    expect(await uploadErrorCode(checkImageFile(fakeFile('application/pdf')))).toBe('invalidType')
  })

  it('refuse un fichier de plus de 10 Mo', async () => {
    const file = fakeFile('image/jpeg', 10 * 1024 * 1024 + 1)
    expect(await uploadErrorCode(checkImageFile(file))).toBe('tooLarge')
  })

  it('refuse une page trop haute une fois ramenée à 1 920 px de large', async () => {
    stubBitmap(1920, 6001)
    expect(await uploadErrorCode(checkImageFile(fakeFile('image/webp')))).toBe('tooTall')
  })

  it('signale une image illisible', async () => {
    vi.stubGlobal('createImageBitmap', () => Promise.reject(new Error('decode')))
    expect(await uploadErrorCode(checkImageFile(fakeFile('image/png')))).toBe('unreadable')
  })
})

describe('useImageUpload', () => {
  const input = {
    mode: 'page' as const,
    file: fakeFile('image/png'),
    name: 'Boutique',
    retentionConsent: false,
  }

  it('traduit un quota atteint (429) en message dédié', async () => {
    registerEndpoint('/api/projects', {
      method: 'POST',
      handler: (event) => {
        event.node.res.statusCode = 429
        return { statusMessage: 'Quota mensuel atteint' }
      },
    })
    const { upload, uploading } = useImageUpload()
    expect(await uploadErrorCode(upload({ ...input, captchaToken: 'token' }))).toBe('quota')
    expect(uploading.value).toBe(false)
  })
})
