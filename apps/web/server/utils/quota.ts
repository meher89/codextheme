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

// Consomme une page du quota de façon atomique : une seule requête SQL, donc deux jobs lancés
// en même temps ne peuvent pas dépasser la limite. Renvoie false si le quota est épuisé.
export async function consumePageQuota(db: DbOrTransaction, userId: string, now = new Date()) {
  const month = currentMonth(now)
  const limit = useServerEnv().FREE_PAGES_PER_MONTH
  const rows = await db
    .insert(monthlyUsage)
    .values({ userId, month, pagesUsed: 1 })
    .onConflictDoUpdate({
      target: [monthlyUsage.userId, monthlyUsage.month],
      set: { pagesUsed: sql`${monthlyUsage.pagesUsed} + 1`, updatedAt: new Date() },
      setWhere: sql`${monthlyUsage.pagesUsed} < ${limit}`,
    })
    .returning({ pagesUsed: monthlyUsage.pagesUsed })
  return rows.length > 0
}

// Rend une page au quota (job qui n'a pas pu démarrer à cause d'une panne de notre côté).
export async function refundPageQuota(
  db: Pick<Database, 'update'>,
  userId: string,
  month: string,
): Promise<void> {
  await db
    .update(monthlyUsage)
    .set({ pagesUsed: sql`GREATEST(${monthlyUsage.pagesUsed} - 1, 0)`, updatedAt: new Date() })
    .where(and(eq(monthlyUsage.userId, userId), eq(monthlyUsage.month, month)))
}
