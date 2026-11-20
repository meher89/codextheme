import {
  DeleteObjectCommand,
  DeleteObjectsCommand,
  GetObjectCommand,
  HeadObjectCommand,
  ListObjectsV2Command,
  NotFound,
  PutObjectCommand,
  S3Client,
} from '@aws-sdk/client-s3'
import { getSignedUrl } from '@aws-sdk/s3-request-presigner'

const UPLOAD_URL_TTL_SECONDS = 5 * 60

let client: S3Client | undefined

function useS3(): S3Client {
  if (!client) {
    const env = useServerEnv()
    client = new S3Client({
      endpoint: env.S3_ENDPOINT,
      region: env.S3_REGION,
      forcePathStyle: true,
      credentials: { accessKeyId: env.S3_ACCESS_KEY, secretAccessKey: env.S3_SECRET_KEY },
    })
  }
  return client
}

// Toutes les clés commencent par l'identifiant de l'utilisateur (isolation des données).
export function projectImageKey(
  userId: string,
  projectId: string,
  contentType: ImageContentType,
): string {
  return `users/${userId}/projects/${projectId}/source.${IMAGE_EXTENSIONS[contentType]}`
}

// Mode composants : une image par composant, numérotée dans l'ordre de la page.
export function componentImageKey(
  userId: string,
  projectId: string,
  position: number,
  contentType: ImageContentType,
): string {
  return `users/${userId}/projects/${projectId}/images/${position}.${IMAGE_EXTENSIONS[contentType]}`
}

export function isKeyOwnedBy(key: string, userId: string): boolean {
  return key.startsWith(`users/${userId}/`)
}

// URL présignée PUT (R2 ne gère pas le POST présigné). Le type et la taille annoncés sont signés :
// le stockage refuse un envoi qui ne correspond pas. La taille réelle est revérifiée à la confirmation.
export async function createUploadUrl(key: string, contentType: string, size: number) {
  const command = new PutObjectCommand({
    Bucket: useServerEnv().S3_BUCKET,
    Key: key,
    ContentType: contentType,
    ContentLength: size,
  })
  const url = await getSignedUrl(useS3(), command, {
    expiresIn: UPLOAD_URL_TTL_SECONDS,
    signableHeaders: new Set(['content-type', 'content-length']),
  })
  return { url, headers: { 'Content-Type': contentType }, expiresIn: UPLOAD_URL_TTL_SECONDS }
}

export interface StoredObjectInfo {
  size: number
  contentType: string | undefined
}

// Renvoie null si l'objet n'existe pas.
export async function headObject(key: string): Promise<StoredObjectInfo | null> {
  try {
    const result = await useS3().send(
      new HeadObjectCommand({ Bucket: useServerEnv().S3_BUCKET, Key: key }),
    )
    return { size: result.ContentLength ?? 0, contentType: result.ContentType }
  } catch (error) {
    if (error instanceof NotFound) return null
    throw error
  }
}

const DOWNLOAD_URL_TTL_SECONDS = 5 * 60

// URL de lecture signée et temporaire : le navigateur affiche l'image sans que le stockage soit
// public. À n'appeler qu'après avoir vérifié que la ressource appartient à l'utilisateur.
export async function createDownloadUrl(key: string, filename?: string): Promise<string> {
  const command = new GetObjectCommand({
    Bucket: useServerEnv().S3_BUCKET,
    Key: key,
    // Nom proposé par le navigateur au téléchargement (ex. « boutique.zip »).
    ResponseContentDisposition: filename ? `attachment; filename="${filename}"` : undefined,
  })
  return getSignedUrl(useS3(), command, { expiresIn: DOWNLOAD_URL_TTL_SECONDS })
}

// Lit un petit fichier texte (ex. l'IR JSON produite par le worker), avec une taille maximale.
export async function readTextObject(key: string, maxBytes: number): Promise<string> {
  const result = await useS3().send(
    new GetObjectCommand({ Bucket: useServerEnv().S3_BUCKET, Key: key }),
  )
  if ((result.ContentLength ?? 0) > maxBytes || !result.Body) {
    throw new Error(`Objet S3 trop lourd ou vide : ${key}`)
  }
  return result.Body.transformToString('utf-8')
}

export async function readBinaryObject(key: string, maxBytes: number): Promise<Buffer> {
  const result = await useS3().send(
    new GetObjectCommand({ Bucket: useServerEnv().S3_BUCKET, Key: key }),
  )
  if ((result.ContentLength ?? 0) > maxBytes || !result.Body) {
    throw new Error(`Objet S3 trop lourd ou vide : ${key}`)
  }
  return Buffer.from(await result.Body.transformToByteArray())
}

export async function writeTextObject(key: string, body: string, contentType: string) {
  await useS3().send(
    new PutObjectCommand({
      Bucket: useServerEnv().S3_BUCKET,
      Key: key,
      Body: body,
      ContentType: contentType,
    }),
  )
}

export async function deleteObject(key: string): Promise<void> {
  await useS3().send(new DeleteObjectCommand({ Bucket: useServerEnv().S3_BUCKET, Key: key }))
}

export async function deletePrefix(prefix: string): Promise<number> {
  const bucket = useServerEnv().S3_BUCKET
  const s3 = useS3()
  let deleted = 0
  let continuationToken: string | undefined
  do {
    const list = await s3.send(
      new ListObjectsV2Command({ Bucket: bucket, Prefix: prefix, ContinuationToken: continuationToken }),
    )
    const keys = (list.Contents ?? []).map((obj) => obj.Key).filter(Boolean) as string[]
    if (keys.length > 0) {
      await s3.send(
        new DeleteObjectsCommand({
          Bucket: bucket,
          Delete: { Objects: keys.map((Key) => ({ Key })), Quiet: true },
        }),
      )
      deleted += keys.length
    }
    continuationToken = list.IsTruncated ? list.NextContinuationToken : undefined
  } while (continuationToken)
  return deleted
}
