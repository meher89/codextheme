import type { IrDocument } from '@codextheme/schema'
import { relations, sql } from 'drizzle-orm'
import {
  boolean,
  check,
  index,
  integer,
  jsonb,
  numeric,
  pgEnum,
  pgTable,
  primaryKey,
  text,
  timestamp,
  unique,
  uuid,
} from 'drizzle-orm/pg-core'
import { user } from './auth-schema'

export * from './auth-schema'

const createdAt = () => timestamp('created_at', { withTimezone: true }).defaultNow().notNull()
const updatedAt = () =>
  timestamp('updated_at', { withTimezone: true })
    .defaultNow()
    .$onUpdate(() => new Date())
    .notNull()

export const jobTypeEnum = pgEnum('job_type', ['detection', 'generation'])
export const jobStatusEnum = pgEnum('job_status', ['queued', 'running', 'succeeded', 'failed'])
export const consentKindEnum = pgEnum('consent_kind', ['image_retention_12_months'])
// page : une capture de page entière, découpée par l'IA.
// components : une image par composant, type choisi par le client (SPEC § 2, étape 1).
export const projectModeEnum = pgEnum('project_mode', ['page', 'components'])

// Un projet = une ou plusieurs images importées et tout ce qui en découle.
export const projects = pgTable(
  'projects',
  {
    id: uuid('id').primaryKey().defaultRandom(),
    userId: text('user_id')
      .notNull()
      .references(() => user.id, { onDelete: 'cascade' }),
    name: text('name').notNull(),
    mode: projectModeEnum('mode').default('page').notNull(),
    // Mode page : la capture. Mode composants : null (voir project_images).
    imageKey: text('image_key'),
    // Consentement donné à la création (copie de la dernière ligne de `consents`).
    retentionConsent: boolean('retention_consent').default(false).notNull(),
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (table) => [index('projects_user_id_idx').on(table.userId)],
)

// Un job = un traitement asynchrone du worker (détection, puis génération).
export const jobs = pgTable(
  'jobs',
  {
    id: uuid('id').primaryKey().defaultRandom(),
    projectId: uuid('project_id')
      .notNull()
      .references(() => projects.id, { onDelete: 'cascade' }),
    // Dupliqué depuis le projet pour vérifier l'accès sans jointure.
    userId: text('user_id')
      .notNull()
      .references(() => user.id, { onDelete: 'cascade' }),
    type: jobTypeEnum('type').notNull(),
    status: jobStatusEnum('status').default('queued').notNull(),
    progress: integer('progress').default(0).notNull(),
    step: text('step'),
    imageKey: text('image_key').notNull(),
    zipKey: text('zip_key'),
    ir: jsonb('ir').$type<IrDocument>(),
    irVersion: text('ir_version'),
    promptVersion: text('prompt_version'),
    inputTokens: integer('input_tokens').default(0).notNull(),
    outputTokens: integer('output_tokens').default(0).notNull(),
    costUsd: numeric('cost_usd', { precision: 10, scale: 4 }).default('0').notNull(),
    error: text('error'),
    startedAt: timestamp('started_at', { withTimezone: true }),
    finishedAt: timestamp('finished_at', { withTimezone: true }),
    createdAt: createdAt(),
    updatedAt: updatedAt(),
  },
  (table) => [
    index('jobs_project_id_idx').on(table.projectId),
    index('jobs_user_id_idx').on(table.userId),
    check('jobs_progress_range', sql`${table.progress} BETWEEN 0 AND 100`),
  ],
)

// Mode composants : une image par composant, dans l'ordre de la page.
// `kind` = type choisi dans la liste (header, carousel…) ou « other » ; `name` = nom du fichier
// généré (components/<name>.html), unique dans le projet.
export const projectImages = pgTable(
  'project_images',
  {
    id: uuid('id').primaryKey().defaultRandom(),
    projectId: uuid('project_id')
      .notNull()
      .references(() => projects.id, { onDelete: 'cascade' }),
    userId: text('user_id')
      .notNull()
      .references(() => user.id, { onDelete: 'cascade' }),
    position: integer('position').notNull(),
    kind: text('kind').notNull(),
    name: text('name').notNull(),
    imageKey: text('image_key').notNull(),
    createdAt: createdAt(),
  },
  (table) => [
    index('project_images_project_id_idx').on(table.projectId),
    unique('project_images_project_name_unique').on(table.projectId, table.name),
    unique('project_images_project_position_unique').on(table.projectId, table.position),
  ],
)

// Quota : nombre de pages consommées par utilisateur et par mois (mode page : 1 par capture,
// mode composants : 1 par image).
export const monthlyUsage = pgTable(
  'monthly_usage',
  {
    userId: text('user_id')
      .notNull()
      .references(() => user.id, { onDelete: 'cascade' }),
    // Format AAAA-MM (UTC)
    month: text('month').notNull(),
    pagesUsed: integer('pages_used').default(0).notNull(),
    updatedAt: updatedAt(),
  },
  (table) => [primaryKey({ columns: [table.userId, table.month] })],
)

// Historique des consentements (RGPD) : on n'efface jamais, la dernière ligne fait foi.
export const consents = pgTable(
  'consents',
  {
    id: uuid('id').primaryKey().defaultRandom(),
    userId: text('user_id')
      .notNull()
      .references(() => user.id, { onDelete: 'cascade' }),
    projectId: uuid('project_id').references(() => projects.id, { onDelete: 'cascade' }),
    kind: consentKindEnum('kind').notNull(),
    granted: boolean('granted').notNull(),
    createdAt: createdAt(),
  },
  (table) => [index('consents_user_id_idx').on(table.userId)],
)

// Callbacks déjà traités : refuse les rejeux (nonce) et rend chaque étape idempotente.
export const processedCallbacks = pgTable(
  'processed_callbacks',
  {
    nonce: text('nonce').primaryKey(),
    jobId: uuid('job_id')
      .notNull()
      .references(() => jobs.id, { onDelete: 'cascade' }),
    eventKey: text('event_key').notNull(),
    receivedAt: timestamp('received_at', { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => [unique('processed_callbacks_job_event_unique').on(table.jobId, table.eventKey)],
)

export const projectsRelations = relations(projects, ({ one, many }) => ({
  user: one(user, { fields: [projects.userId], references: [user.id] }),
  jobs: many(jobs),
  images: many(projectImages),
}))

export const projectImagesRelations = relations(projectImages, ({ one }) => ({
  project: one(projects, { fields: [projectImages.projectId], references: [projects.id] }),
}))

export const jobsRelations = relations(jobs, ({ one }) => ({
  project: one(projects, { fields: [jobs.projectId], references: [projects.id] }),
}))
