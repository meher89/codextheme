import { defineVitestProject } from '@nuxt/test-utils/config'
import { defineConfig } from 'vitest/config'

// Trois groupes de tests (voir README, « Comment vérifier ») :
// - unit : code serveur, contre la base PostgreSQL de test (app_test, via Docker) ;
// - nuxt : composables, dans un environnement Nuxt simulé ;
// - e2e  : parcours complet contre l'application lancée avec `pnpm dev` (commande séparée).
export default defineConfig({
  test: {
    projects: [
      {
        test: {
          name: 'unit',
          include: ['test/unit/**/*.test.ts'],
          environment: 'node',
          globalSetup: ['test/unit/global-setup.ts'],
          setupFiles: ['test/unit/setup.ts'],
          // Les tests partagent la base de test : on les exécute l'un après l'autre.
          fileParallelism: false,
        },
      },
      await defineVitestProject({
        test: {
          name: 'nuxt',
          include: ['test/nuxt/**/*.test.ts'],
          environment: 'nuxt',
        },
      }),
      {
        test: {
          name: 'e2e',
          include: ['test/e2e/**/*.test.ts'],
          environment: 'node',
          testTimeout: 30_000,
          fileParallelism: false,
        },
      },
    ],
  },
})
