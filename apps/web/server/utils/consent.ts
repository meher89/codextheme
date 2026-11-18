import { eq } from 'drizzle-orm'
import { consents, projects } from '../db/schema'

type DbOrTransaction = Pick<Database, 'insert' | 'update'>

// Enregistre le choix de l'utilisateur (opt-in conservation 12 mois) pour un projet.
// Une nouvelle ligne est ajoutée à chaque choix : l'historique horodaté sert de preuve (RGPD).
export async function recordRetentionConsent(
  db: DbOrTransaction,
  input: { userId: string; projectId: string; granted: boolean },
): Promise<void> {
  await db.insert(consents).values({
    userId: input.userId,
    projectId: input.projectId,
    kind: 'image_retention_12_months',
    granted: input.granted,
  })
  await db
    .update(projects)
    .set({ retentionConsent: input.granted })
    .where(eq(projects.id, input.projectId))
}
