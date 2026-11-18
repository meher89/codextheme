import { FetchError } from 'ofetch'

export type UploadErrorCode =
  | 'invalidType'
  | 'tooLarge'
  | 'tooTall'
  | 'unreadable'
  | 'quota'
  | 'captcha'
  | 'unavailable'
  | 'failed'

export class UploadError extends Error {
  constructor(public readonly code: UploadErrorCode) {
    super(code)
  }
}

export interface ImageCheck {
  width: number
  height: number
}

// Vérifications côté navigateur, pour un message immédiat. Le serveur et le worker revérifient tout.
export async function checkImageFile(file: File): Promise<ImageCheck> {
  if (!imageContentTypes.some((type) => type === file.type)) throw new UploadError('invalidType')
  if (file.size > MAX_UPLOAD_BYTES) throw new UploadError('tooLarge')

  const bitmap = await createImageBitmap(file).catch(() => {
    throw new UploadError('unreadable')
  })
  const { width, height } = bitmap
  bitmap.close()
  if (normalizedHeight(width, height) > MAX_NORMALIZED_HEIGHT) throw new UploadError('tooTall')
  return { width, height }
}

interface UploadTarget {
  url: string
  headers: Record<string, string>
}

// Envoi direct au stockage S3 avec suivi de progression (fetch ne donne pas la progression d'envoi).
function putFile(target: UploadTarget, file: File, onProgress: (percent: number) => void) {
  return new Promise<void>((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.open('PUT', target.url)
    for (const [name, value] of Object.entries(target.headers))
      request.setRequestHeader(name, value)
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100))
    }
    request.onload = () =>
      request.status >= 200 && request.status < 300 ? resolve() : reject(new UploadError('failed'))
    request.onerror = () => reject(new UploadError('failed'))
    request.send(file)
  })
}

function toUploadError(error: unknown): UploadError {
  if (error instanceof UploadError) return error
  if (error instanceof FetchError) {
    if (error.statusCode === 429) return new UploadError('quota')
    if (error.statusCode === 400 && error.statusMessage === 'Captcha invalide') {
      return new UploadError('captcha')
    }
    if (error.statusCode === 503) return new UploadError('unavailable')
  }
  return new UploadError('failed')
}

export interface UploadInput {
  file: File
  name: string
  retentionConsent: boolean
  captchaToken: string
}

export function useImageUpload() {
  const progress = ref(0)
  const uploading = ref(false)

  // Crée le projet, envoie l'image, puis lance l'analyse. Renvoie l'identifiant du projet.
  async function upload(input: UploadInput): Promise<string> {
    uploading.value = true
    progress.value = 0
    try {
      const { projectId, upload: target } = await $fetch('/api/projects', {
        method: 'POST',
        body: {
          name: input.name,
          contentType: input.file.type,
          size: input.file.size,
          retentionConsent: input.retentionConsent,
        },
      })
      await putFile(target, input.file, (percent) => (progress.value = percent))
      await $fetch(`/api/projects/${projectId}/jobs`, {
        method: 'POST',
        headers: { 'x-captcha-response': input.captchaToken },
      })
      return projectId
    } catch (error) {
      throw toUploadError(error)
    } finally {
      uploading.value = false
    }
  }

  return { upload, progress, uploading }
}
