import type { ComponentManifest } from '@codextheme/schema'
import { asc, eq } from 'drizzle-orm'
import { projectImages } from '../db/schema'

type ProjectImage = typeof projectImages.$inferSelect

// Dossier du projet sur S3 : users/<utilisateur>/projects/<projet> (quatre premiers segments).
// Fonctionne pour toutes les clés du projet (source.png, images/0.png, jobs/…).
export function projectDirOf(key: string): string {
  return key.split('/').slice(0, 4).join('/')
}

// Mode composants : la liste ordonnée des images, que le worker assemble en une seule page.
// Écrite une fois au lancement ; la clé est fixe, les jobs de détection et de génération la lisent.
export function manifestKeyOf(userId: string, projectId: string): string {
  return `users/${userId}/projects/${projectId}/manifest.json`
}

// Mode composants : image assemblée par le worker pendant la détection (toutes les images les
// unes sous les autres). Les rectangles de l'IR se rapportent à cette image.
export function compositeKeyOf(userId: string, projectId: string): string {
  return `users/${userId}/projects/${projectId}/composite.png`
}

export async function listProjectImages(projectId: string): Promise<ProjectImage[]> {
  return useDb().query.projectImages.findMany({
    where: eq(projectImages.projectId, projectId),
    orderBy: asc(projectImages.position),
  })
}

export function buildManifest(images: ProjectImage[]): ComponentManifest {
  return {
    components: images.map((image) => ({
      position: image.position,
      kind: image.kind,
      name: image.name,
      category: COMPONENT_KINDS[image.kind as ComponentKind]?.category ?? 'custom',
      imageKey: image.imageKey,
    })),
  }
}
