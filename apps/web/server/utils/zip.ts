import AdmZip from 'adm-zip'
import { and, desc, eq } from 'drizzle-orm'
import { jobs } from '../db/schema'

const MAX_ZIP_BYTES = 50 * 1024 * 1024
const ZIP_ROOT = 'site/'

export interface ZipFile {
  path: string
  content: string
}

export async function readProjectZip(
  userId: string,
  projectId: string,
): Promise<{ zipKey: string; files: ZipFile[] }> {
  const generation = await useDb().query.jobs.findFirst({
    where: and(
      eq(jobs.projectId, projectId),
      eq(jobs.type, 'generation'),
      eq(jobs.status, 'succeeded'),
    ),
    orderBy: desc(jobs.createdAt),
    columns: { zipKey: true },
  })
  const zipKey = generation?.zipKey
  if (!zipKey || !isKeyOwnedBy(zipKey, userId)) {
    throw createError({ statusCode: 404, statusMessage: 'Not Found' })
  }

  const buffer = await readBinaryObject(zipKey, MAX_ZIP_BYTES)
  const zip = new AdmZip(buffer)
  const files: ZipFile[] = []
  for (const entry of zip.getEntries()) {
    if (entry.isDirectory) continue
    const path = entry.entryName.startsWith(ZIP_ROOT)
      ? entry.entryName.slice(ZIP_ROOT.length)
      : entry.entryName
    if (!path) continue
    files.push({ path, content: entry.getData().toString('utf-8') })
  }
  return { zipKey, files }
}
