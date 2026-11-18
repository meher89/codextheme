# CLAUDE.md — Règles du projet pour Claude Code

## À lire en premier
1. **SPEC.md** : cahier des charges (produit, parcours utilisateur, MVP, critères d'acceptation). C'est la référence.
2. **README.md** : architecture, structure du dépôt, installation.

Si une demande contredit SPEC.md, signale-le et demande avant d'agir.

## Le produit en une phrase
Un SaaS qui analyse une image d'interface (capture d'écran, maquette), détecte ses sections (header, footer, hero, product card, modal…), laisse l'utilisateur corriger les zones dans un éditeur visuel, puis génère pour chaque section du code **HTML5 + Bootstrap 5.3 + CSS + JS vanilla**, exporté en ZIP.

## Stack (ne pas changer sans demander)
- **Application web :** Nuxt 4 + Vue 3 + TypeScript strict + Tailwind + shadcn-vue + Pinia + Zod
- **Éditeur de zones :** Konva.js (vue-konva) · **Éditeur de code :** Monaco Editor
- **Base de données :** PostgreSQL + Drizzle ORM (gérée uniquement par l'app Nuxt)
- **Auth :** Better Auth · **Paiements (après le MVP) :** Stripe
- **Service IA :** Python 3.12 + FastAPI + Celery + Redis, géré avec uv
- **IA :** modèle de vision (API Claude) avec sortie JSON structurée + OpenCV
- **Contrôle qualité :** Playwright + comparaison d'images (SSIM)
- **Stockage :** compatible S3 (MinIO en local, Cloudflare R2 en production)
- **Monorepo :** pnpm workspaces + Turborepo · **Environnement de dev :** Docker Compose

⚠️ **Ne pas confondre :** l'interface de NOTRE application utilise **Tailwind**. Le **code généré pour les utilisateurs** utilise **Bootstrap 5.3**. Ne jamais mélanger les deux.

## Règles d'architecture
1. Le **JSON central (IR)** défini dans `packages/schema/ir.schema.json` est le seul contrat entre les parties. Ne jamais écrire les types à la main en double : générer TS/Zod et Pydantic avec `pnpm schema:gen`.
2. Seul `apps/web` accède à PostgreSQL. Le worker renvoie ses résultats par le callback interne signé.
3. Le worker est **sans état** : il lit et écrit uniquement sur S3.
4. Toute sortie de l'IA est **validée par le schéma** avant d'être utilisée. Si elle est invalide : relancer avec le message d'erreur, 2 tentatives maximum.
5. Les **prompts IA** sont dans `apps/worker/app/llm/prompts/`, sous forme de fichiers versionnés (`detect.v1.md`, `generate.v1.md`). Jamais de long prompt directement dans le code. Chaque job enregistre la version du prompt utilisée.
6. La génération se fait **composant par composant**, jamais « toute la page en un seul appel ».
7. Les corrections faites par l'utilisateur dans l'éditeur sont toujours enregistrées : elles servent à améliorer la détection.

## Règles pour le code GÉNÉRÉ (sortie utilisateur)
- HTML5 sémantique (`header`, `nav`, `main`, `section`, `footer`)
- Bootstrap 5.3 en priorité. CSS personnalisé seulement si Bootstrap ne suffit pas
- JavaScript vanilla, **sans jQuery**
- Responsive (mobile, tablette, desktop) et accessible (`alt`, ARIA, contraste, clavier)
- **Aucun style inline.** Couleurs, polices et espacements dans `css/tokens.css` (variables CSS)
- Un fichier par composant : `components/header.html`, `css/components/header.css`, `js/components/cart.js`
- Code formaté avec Prettier
- Structure du ZIP : voir SPEC.md § 2, étape 6

## Style de code (notre application)
- **TypeScript :** mode strict, jamais de `any`, `<script setup lang="ts">`, composables dans `app/composables/`.
- **Composants Vue :** noms en PascalCase, un composant par fichier, props typées avec `defineProps<...>()`.
- **Python :** type hints partout, ruff + mypy sans erreur, Pydantic pour toutes les entrées et sorties.
- Petites fonctions, noms clairs, pas de code mort ni de code commenté.
- Secrets uniquement dans les variables d'environnement. Mettre à jour `.env.example` à chaque nouvelle variable.

## Méthode de travail
- **Avant une grosse modification :** propose un plan court (fichiers à créer ou modifier, risques), puis **attends ma validation**.
- Travaille **par petites étapes**. Chaque étape doit compiler, passer le lint et passer les tests.
- Écris des tests : pytest pour le pipeline IA (avec les images de `apps/worker/tests/fixtures/`), Vitest pour les routes serveur et les composables.
- En cas de doute sur une version ou l'API d'une librairie, **vérifie la documentation officielle**. Ne devine pas.
- Si une demande n'est pas claire ou si deux règles se contredisent, **pose la question**. N'invente pas.
- L'équipe débute en Vue/Nuxt : explique brièvement les choix importants dans ton résumé.
- **Après chaque étape :** résume ce qui a changé, puis donne les commandes à lancer et le résultat attendu.

## Commandes
- `docker compose up -d` : PostgreSQL, Redis, MinIO
- `pnpm dev` : web (http://localhost:3000) + worker (http://localhost:8000)
- `pnpm lint` · `pnpm typecheck` · `pnpm test`
- `pnpm schema:gen` : régénérer les types depuis `ir.schema.json`
- `pnpm --filter web db:migrate` : migrations de la base de données

## Git
- Une branche par fonctionnalité : `feature/nom-court`
- Commits conventionnels : `feat:`, `fix:`, `chore:`, `docs:`, `test:`
- Ne jamais commiter `.env` ni de clés API