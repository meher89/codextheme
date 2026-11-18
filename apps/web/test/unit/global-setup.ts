import { drizzle } from 'drizzle-orm/node-postgres'
import { migrate } from 'drizzle-orm/node-postgres/migrator'
import pg from 'pg'
import { loadRootEnv, requireEnv } from '../env'

// Applique les migrations sur la base de test avant tous les tests « unit ».
export default async function setup(): Promise<void> {
  loadRootEnv()
  const pool = new pg.Pool({ connectionString: requireEnv('DATABASE_URL_TEST') })
  try {
    await migrate(drizzle(pool), { migrationsFolder: 'server/db/migrations' })
  } catch (error) {
    throw new Error(
      'Base de test injoignable. Lancez `docker compose up -d` puis relancez les tests.',
      { cause: error },
    )
  } finally {
    await pool.end()
  }
}
