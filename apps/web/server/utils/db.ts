import { drizzle, type NodePgDatabase } from 'drizzle-orm/node-postgres'
import { Pool } from 'pg'
import * as schema from '../db/schema'

export type Database = NodePgDatabase<typeof schema>

let database: Database | undefined

// Connexion unique (pool) créée au premier usage.
export function useDb(): Database {
  if (!database) {
    const pool = new Pool({ connectionString: useServerEnv().DATABASE_URL, max: 10 })
    database = drizzle(pool, { schema })
  }
  return database
}

export { schema }
