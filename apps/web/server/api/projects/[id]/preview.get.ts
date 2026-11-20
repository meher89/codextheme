// Renvoie le HTML complet (index.html + CSS inline) pour l'aperçu dans une iframe sandbox.
// Les styles de chaque composant sont injectés dans le <head> pour que l'aperçu fonctionne
// sans accès au système de fichiers (file:// ou serveur de fichiers).
export default defineEventHandler(async (event) => {
  const user = await requireUser(event)
  const projectId = getIdParam(event)
  await requireOwnedProject(user.id, projectId)

  const { files } = await readProjectZip(user.id, projectId)
  const index = files.find((f) => f.path === 'index.html')
  if (!index) throw createError({ statusCode: 404, statusMessage: 'Not Found' })

  const cssFiles = files.filter((f) => f.path.endsWith('.css'))
  const inlineCss = cssFiles.map((f) => `<style>/* ${f.path} */\n${f.content}</style>`).join('\n')

  const html = index.content.replace('</head>', `${inlineCss}\n</head>`)

  setHeader(event, 'Content-Type', 'text/html; charset=utf-8')
  setHeader(event, 'Cache-Control', 'private, max-age=300')
  return html
})
