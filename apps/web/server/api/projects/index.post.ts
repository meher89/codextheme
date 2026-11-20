import { randomUUID } from 'node:crypto'
import { projectImages, projects } from '../../db/schema'

// Étape 1 de l'import : crée le projet, enregistre le consentement et renvoie les URL d'envoi
// présignées. Le navigateur envoie ensuite chaque image directement au stockage S3.
// Mode page : une capture. Mode composants : une image par composant (SPEC § 2, étape 1).
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const body = await readValidatedBody(event, createProjectBodySchema.parse)
  await assertProjectCreationAllowed(user.id)

  const projectId = randomUUID()
  const files: { key: string; contentType: ImageContentType; size: number }[] =
    body.mode === 'page'
      ? [
          {
            key: projectImageKey(user.id, projectId, body.contentType),
            contentType: body.contentType,
            size: body.size,
          },
        ]
      : body.images.map((image, position) => ({
          key: componentImageKey(user.id, projectId, position, image.contentType),
          contentType: image.contentType,
          size: image.size,
        }))

  await useDb().transaction(async (tx) => {
    await tx.insert(projects).values({
      id: projectId,
      userId: user.id,
      name: body.name,
      mode: body.mode,
      imageKey: body.mode === 'page' ? files[0]?.key : null,
    })
    if (body.mode === 'components') {
      await tx.insert(projectImages).values(
        body.images.map((image, position) => ({
          projectId,
          userId: user.id,
          position,
          kind: image.kind,
          name: image.name,
          imageKey: files[position]?.key ?? '',
        })),
      )
    }
    await recordRetentionConsent(tx, {
      userId: user.id,
      projectId,
      granted: body.retentionConsent,
    })
  })

  const uploads = await Promise.all(
    files.map((file) => createUploadUrl(file.key, file.contentType, file.size)),
  )
  useLogger('projects').info('project created', {
    projectId,
    userId: user.id,
    mode: body.mode,
    images: files.length,
  })
  setResponseStatus(event, 201)
  // `upload` : compatibilité avec le mode page (une seule image).
  return { projectId, mode: body.mode, upload: uploads[0], uploads }
})
