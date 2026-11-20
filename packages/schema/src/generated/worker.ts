// Fichier généré par `pnpm schema:gen` depuis worker.schema.json. Ne pas modifier.
import { z } from 'zod'

export const jobTypeSchema = z.enum(['detection', 'generation'])
export type JobType = z.infer<typeof jobTypeSchema>

export const componentManifestSchema = z
  .object({
    components: z
      .array(
        z
          .object({
            position: z.number().int().gte(0),
            kind: z.string().min(1).max(32),
            name: z
              .string()
              .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
              .max(64)
              .describe('Nom du fichier généré (components/<name>.html), en kebab-case.'),
            category: z
              .string()
              .min(1)
              .max(32)
              .describe("Catégorie de section de l'IR (voir ir.schema.json, SectionCategory)."),
            imageKey: z.string().min(1).max(512),
          })
          .strict(),
      )
      .min(1)
      .max(12),
  })
  .strict()
  .describe(
    'Mode composants : liste ordonnée des images (une par composant), écrite par le web sur S3 (manifestKey).',
  )
export type ComponentManifest = z.infer<typeof componentManifestSchema>

export const jobRequestSchema = z
  .object({
    jobId: z.string().uuid(),
    jobType: z.enum(['detection', 'generation']),
    imageKey: z
      .string()
      .min(1)
      .max(512)
      .describe("Clé S3 de l'image source (préfixée par l'identifiant utilisateur)."),
    callbackUrl: z.string().url().describe("URL du callback interne de l'application web."),
    manifestKey: z
      .string()
      .min(1)
      .max(512)
      .describe(
        'Mode composants : clé S3 de la liste ordonnée des images (une par composant). Le worker les assemble en une seule page.',
      )
      .optional(),
    irKey: z
      .string()
      .min(1)
      .max(512)
      .describe(
        "Clé S3 de l'IR à générer (préfixée par l'identifiant utilisateur). Obligatoire pour un job de génération ; vérifié par le worker.",
      )
      .optional(),
  })
  .strict()
  .describe('Web → worker (POST /jobs) : demande de traitement.')
export type JobRequest = z.infer<typeof jobRequestSchema>

export const jobEventSchema = z.enum(['progress', 'succeeded', 'failed'])
export type JobEvent = z.infer<typeof jobEventSchema>

export const jobUsageSchema = z
  .object({
    inputTokens: z.number().int().gte(0),
    outputTokens: z.number().int().gte(0),
    costUsd: z.number().gte(0),
  })
  .strict()
  .describe("Consommation de l'IA pour ce job (cumul).")
export type JobUsage = z.infer<typeof jobUsageSchema>

export const jobErrorSchema = z
  .object({
    code: z.enum([
      'invalid_image',
      'image_too_large',
      'budget_exceeded',
      'ai_invalid_output',
      'internal_error',
    ]),
    message: z.string().max(1000),
  })
  .strict()
export type JobError = z.infer<typeof jobErrorSchema>

export const jobCallbackSchema = z
  .object({
    jobId: z.string().uuid(),
    event: z.enum(['progress', 'succeeded', 'failed']),
    eventKey: z
      .string()
      .regex(new RegExp('^[a-z]+(:[a-z0-9_-]+)?$'))
      .max(64)
      .describe(
        "Clé d'idempotence de l'événement, unique par job (ex. progress:download, succeeded).",
      ),
    step: z.string().max(64).optional(),
    progress: z.number().int().gte(0).lte(100).optional(),
    resultKey: z
      .string()
      .max(512)
      .describe('Clé S3 du résultat (IR JSON pour la détection, ZIP pour la génération).')
      .optional(),
    promptVersion: z.string().max(64).optional(),
    usage: z
      .object({
        inputTokens: z.number().int().gte(0),
        outputTokens: z.number().int().gte(0),
        costUsd: z.number().gte(0),
      })
      .strict()
      .describe("Consommation de l'IA pour ce job (cumul).")
      .optional(),
    error: z
      .object({
        code: z.enum([
          'invalid_image',
          'image_too_large',
          'budget_exceeded',
          'ai_invalid_output',
          'internal_error',
        ]),
        message: z.string().max(1000),
      })
      .strict()
      .optional(),
  })
  .strict()
  .describe("Worker → web (callback interne). Le résultat est écrit sur S3 AVANT l'envoi.")
export type JobCallback = z.infer<typeof jobCallbackSchema>

export const workerMessagesSchema = z
  .object({
    jobRequest: z
      .object({
        jobId: z.string().uuid(),
        jobType: z.enum(['detection', 'generation']),
        imageKey: z
          .string()
          .min(1)
          .max(512)
          .describe("Clé S3 de l'image source (préfixée par l'identifiant utilisateur)."),
        callbackUrl: z.string().url().describe("URL du callback interne de l'application web."),
        manifestKey: z
          .string()
          .min(1)
          .max(512)
          .describe(
            'Mode composants : clé S3 de la liste ordonnée des images (une par composant). Le worker les assemble en une seule page.',
          )
          .optional(),
        irKey: z
          .string()
          .min(1)
          .max(512)
          .describe(
            "Clé S3 de l'IR à générer (préfixée par l'identifiant utilisateur). Obligatoire pour un job de génération ; vérifié par le worker.",
          )
          .optional(),
      })
      .strict()
      .describe('Web → worker (POST /jobs) : demande de traitement.')
      .optional(),
    jobCallback: z
      .object({
        jobId: z.string().uuid(),
        event: z.enum(['progress', 'succeeded', 'failed']),
        eventKey: z
          .string()
          .regex(new RegExp('^[a-z]+(:[a-z0-9_-]+)?$'))
          .max(64)
          .describe(
            "Clé d'idempotence de l'événement, unique par job (ex. progress:download, succeeded).",
          ),
        step: z.string().max(64).optional(),
        progress: z.number().int().gte(0).lte(100).optional(),
        resultKey: z
          .string()
          .max(512)
          .describe('Clé S3 du résultat (IR JSON pour la détection, ZIP pour la génération).')
          .optional(),
        promptVersion: z.string().max(64).optional(),
        usage: z
          .object({
            inputTokens: z.number().int().gte(0),
            outputTokens: z.number().int().gte(0),
            costUsd: z.number().gte(0),
          })
          .strict()
          .describe("Consommation de l'IA pour ce job (cumul).")
          .optional(),
        error: z
          .object({
            code: z.enum([
              'invalid_image',
              'image_too_large',
              'budget_exceeded',
              'ai_invalid_output',
              'internal_error',
            ]),
            message: z.string().max(1000),
          })
          .strict()
          .optional(),
      })
      .strict()
      .describe("Worker → web (callback interne). Le résultat est écrit sur S3 AVANT l'envoi.")
      .optional(),
    componentManifest: z
      .object({
        components: z
          .array(
            z
              .object({
                position: z.number().int().gte(0),
                kind: z.string().min(1).max(32),
                name: z
                  .string()
                  .regex(new RegExp('^[a-z][a-z0-9]*(-[a-z0-9]+)*$'))
                  .max(64)
                  .describe('Nom du fichier généré (components/<name>.html), en kebab-case.'),
                category: z
                  .string()
                  .min(1)
                  .max(32)
                  .describe("Catégorie de section de l'IR (voir ir.schema.json, SectionCategory)."),
                imageKey: z.string().min(1).max(512),
              })
              .strict(),
          )
          .min(1)
          .max(12),
      })
      .strict()
      .describe(
        'Mode composants : liste ordonnée des images (une par composant), écrite par le web sur S3 (manifestKey).',
      )
      .optional(),
  })
  .strict()
  .describe(
    "Messages échangés entre l'application web et le worker. Les appels sont signés (HMAC) en dehors du corps.",
  )
export type WorkerMessages = z.infer<typeof workerMessagesSchema>
