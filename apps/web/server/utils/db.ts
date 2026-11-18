import { drizzle, type NodePgDatabase } from 'drizzle-orm/node-postgres'
import { Pool } from 'pg'
import * as schema from '../db/schema'

export type Database = NodePgDatabase<typeof schema>

let pool: Pool | undefined
let database: Database | undefined

// Connexion unique (pool) créée au premier usage.
export function useDb(): Database {
  if (!database) {
    pool = new Pool({ connectionString: useServerEnv().DATABASE_URL, max: 10 })
    database = drizzle(pool, { schema })
  }
  return database
}

// Ferme les connexions (fin des tests, arrêt propre du serveur).
export async function closeDb(): Promise<void> {
  await pool?.end()
  pool = undefined
  database = undefined
}

export { schema }
