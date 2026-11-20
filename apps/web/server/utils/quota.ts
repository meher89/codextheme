import { and, eq, sql } from 'drizzle-orm'
import { monthlyUsage } from '../db/schema'

// Mois courant au format AAAA-MM, en UTC (le quota se réinitialise le 1er du mois à 0 h UTC).
export function currentMonth(now: Date = new Date()): string {
  return now.toISOString().slice(0, 7)
}

export interface PageQuota {
  month: string
  used: number
  limit: number
  remaining: number
}

type DbOrTransaction = Pick<Database, 'select' | 'insert'>

export async function getPageQuota(db: DbOrTransaction, userId: string, now = new Date()) {
  const month = currentMonth(now)
  const limit = useServerEnv().FREE_PAGES_PER_MONTH
  const [row] = await db
    .select({ pagesUsed: monthlyUsage.pagesUsed })
    .from(monthlyUsage)
    .where(and(eq(monthlyUsage.userId, userId), eq(monthlyUsage.month, month)))
  const used = row?.pagesUsed ?? 0
  return { month, used, limit, remaining: Math.max(limit - used, 0) } satisfies PageQuota
}

// Consomme des pages du quota de façon atomique (1 par capture en mode page, 1 par image en
// mode composants) : une seule requête SQL, donc deux lancements simultanés ne peuvent pas
// dépasser la limite. Renvoie false si le quota restant est insuffisant (rien n'est consommé).
export async function consumePageQuota(
  db: DbOrTransaction,
  userId: string,
  now = new Date(),
  pages = 1,
) {
  const month = currentMonth(now)
  const limit = useServerEnv().FREE_PAGES_PER_MONTH
  if (pages < 1 || pages > limit) return false
  const rows = await db
    .insert(monthlyUsage)
    .values({ userId, month, pagesUsed: pages })
    .onConflictDoUpdate({
      target: [monthlyUsage.userId, monthlyUsage.month],
      set: { pagesUsed: sql`${monthlyUsage.pagesUsed} + ${pages}`, updatedAt: new Date() },
      setWhere: sql`${monthlyUsage.pagesUsed} + ${pages} <= ${limit}`,
    })
    .returning({ pagesUsed: monthlyUsage.pagesUsed })
  return rows.length > 0
}

// Rend des pages au quota (job qui n'a pas pu démarrer à cause d'une panne de notre côté).
export async function refundPageQuota(
  db: Pick<Database, 'update'>,
  userId: string,
  month: string,
  pages = 1,
): Promise<void> {
  await db
    .update(monthlyUsage)
    .set({
      pagesUsed: sql`GREATEST(${monthlyUsage.pagesUsed} - ${pages}, 0)`,
      updatedAt: new Date(),
    })
    .where(and(eq(monthlyUsage.userId, userId), eq(monthlyUsage.month, month)))
}
