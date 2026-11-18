import { randomUUID } from 'node:crypto'
import { projects } from '../../db/schema'

// Étape 1 de l'import : crée le projet, enregistre le consentement et renvoie une URL d'envoi
// présignée. Le navigateur envoie ensuite l'image directement au stockage S3.
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const body = await readValidatedBody(event, createProjectBodySchema.parse)
  await assertProjectCreationAllowed(user.id)

  const projectId = randomUUID()
  const imageKey = projectImageKey(user.id, projectId, body.contentType)

  await useDb().transaction(async (tx) => {
    await tx.insert(projects).values({ id: projectId, userId: user.id, name: body.name, imageKey })
    await recordRetentionConsent(tx, {
      userId: user.id,
      projectId,
      granted: body.retentionConsent,
    })
  })

  const upload = await createUploadUrl(imageKey, body.contentType, body.size)
  useLogger('projects').info('project created', { projectId, userId: user.id })
  setResponseStatus(event, 201)
  return { projectId, upload }
})
