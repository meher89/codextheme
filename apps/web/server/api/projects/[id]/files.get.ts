// Liste des fichiers du ZIP avec leur contenu (pour l'éditeur de code en lecture seule).
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)
  await requireOwnedProject(user.id, projectId)

  const { files } = await readProjectZip(user.id, projectId)
  return files.filter((f) => f.path.endsWith('.html') || f.path.endsWith('.css'))
})
