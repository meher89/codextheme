# CLAUDE.md — Règles du projet pour Claude Code

## À lire en premier
1. **SPEC.md** : cahier des charges (produit, parcours utilisateur, MVP, critères d'acceptation, questions ouvertes). C'est la référence.
2. **README.md** : architecture, structure du dépôt, installation.

Si une demande contredit SPEC.md, signale-le et demande avant d'agir.

## Le produit en une phrase
Un SaaS qui analyse une image d'interface (capture d'écran, maquette), détecte ses sections (header, footer, hero, product card, modal…), laisse l'utilisateur corriger les zones dans un éditeur visuel, puis génère pour chaque section du code **HTML5 + Bootstrap 5.3 + CSS**, exporté en ZIP. Cible : agences et intégrateurs e-commerce.

## Stack (ne pas changer sans demander)
- **Application web :** Nuxt 4 + Vue 3 + TypeScript strict + Tailwind + shadcn-vue + Pinia + Zod
- **Affichage des zones :** Konva.js (vue-konva), lecture seule dans le MVP (parcours automatique, éditeur après le MVP) · **Affichage du code :** Monaco Editor (lecture seule dans le MVP)
- **Base de données :** PostgreSQL + Drizzle ORM (gérée uniquement par l'app Nuxt)
- **Auth :** Better Auth, Google OAuth uniquement dans le MVP (page d'inscription avec acceptation des CGU, puis Google) · **Paiements (après le MVP) :** Stripe
- **Anti-abus et suivi :** Cloudflare Turnstile, Sentry, logs structurés
- **Service IA :** Python 3.12 + FastAPI + Celery + Redis, géré avec uv
- **IA :** modèle de vision avec sortie JSON structurée + OpenCV. **Fournisseur configurable** (`AI_PROVIDER` : `fake`, `ollama`, `gemini`, `claude`). Claude est la cible ; les autres fournisseurs servent aux essais gratuits (voir SPEC.md § 4, phase 0a). Tout appel à l'IA passe par une interface unique, jamais par le SDK d'un fournisseur directement dans le pipeline
- **Contrôle qualité :** Playwright + score composite (SSIM + layout), calculé hors ligne dans le MVP
- **Stockage :** compatible S3 (RustFS en local, Cloudflare R2 en production). Upload par **URL présignée PUT** uniquement : R2 ne gère pas le POST présigné
- **Monorepo :** pnpm workspaces + Turborepo · **Environnement de dev :** Docker Compose

⚠️ **Ne pas confondre :** l'interface de NOTRE application utilise **Tailwind**. Le **code généré pour les utilisateurs** utilise **Bootstrap 5.3**. Ne jamais mélanger les deux.

## Règles d'architecture
1. Le **JSON central (IR)** défini dans `packages/schema/ir.schema.json` est le seul contrat entre les parties. Ne jamais écrire les types à la main en double : générer TS/Zod et Pydantic avec `pnpm schema:gen`. Chaque IR porte un `irVersion` ; tout changement de schéma s'accompagne d'une migration et de tests croisés TS/Python.
2. Seul `apps/web` accède à PostgreSQL. Le worker renvoie ses résultats par le callback interne.
3. Le worker est **sans état** : il lit et écrit uniquement sur S3 (Redis ne sert qu'à la file, au limiteur et au cache).
4. Le callback interne est **signé (horodatage + nonce), idempotent et relancé** en cas d'échec. Le résultat est **toujours écrit sur S3 avant** le callback.
5. Toute sortie de l'IA est **validée par le schéma** avant d'être utilisée. Si elle est invalide : relancer avec le message d'erreur, 2 tentatives maximum.
6. Les **prompts IA** sont dans `apps/worker/app/llm/prompts/`, sous forme de fichiers versionnés (`detect.v1.md`, `generate.v1.md`). Jamais de long prompt directement dans le code. Chaque job enregistre la version du prompt utilisée.
7. Il y a **deux jobs séparés** : détection, puis génération. La génération se fait **composant par composant**, jamais « toute la page en un seul appel ».
8. Chaque job a un **budget d'appels** (toutes relances confondues) et enregistre son **coût en tokens**. Les appels IA passent par le limiteur Redis, le cache par hash d'image et le prompt caching.
9. Les **quotas** (10 pages par mois) sont vérifiés **côté serveur**. Turnstile protège l'inscription et le lancement d'un job.
10. Les images sont envoyées **directement à S3** par URL présignée. Le worker vérifie les magic bytes et le nombre de pixels avant tout traitement.
11. Les **clés S3 sont préfixées par l'identifiant utilisateur** et chaque route vérifie que la ressource appartient à l'utilisateur connecté.
12. Le **code généré est non fiable** : filtré à la sortie, affiché uniquement dans une iframe `sandbox` (sans `allow-same-origin`) sur un domaine séparé (`PREVIEW_ORIGIN`) avec une CSP stricte. Ne jamais l'afficher sur l'origine de l'application.
13. Les corrections faites par l'utilisateur dans l'éditeur sont toujours enregistrées (IR avant / après). Elles ne sont conservées 12 mois que si l'utilisateur a donné son consentement ; sinon les images sont supprimées après 30 jours.
14. Le progrès d'un job est suivi par **polling toutes les 2 s** (pas de SSE dans le MVP).

## Règles pour le code GÉNÉRÉ (sortie utilisateur)
- HTML5 sémantique (`header`, `nav`, `main`, `section`, `footer`)
- Bootstrap 5.3 par CDN, en priorité. CSS personnalisé seulement si Bootstrap ne suffit pas
- Icônes : **Bootstrap Icons** (`<i class="bi bi-cart" aria-hidden="true"></i>`), chargées depuis le même CDN jsDelivr. Jamais d'autre bibliothèque d'icônes
- **MVP : aucun JavaScript sur mesure.** Seul `bootstrap.bundle.js` est autorisé. Jamais de jQuery
- Responsive (mobile, tablette, desktop) et accessible (`alt`, ARIA, contraste, clavier)
- **Aucun style inline.** Couleurs, polices et espacements **uniquement** via `var(--…)` définies dans `css/tokens.css`
- Classes personnalisées **BEM préfixées par le composant** (`.header__logo`)
- Images recadrées depuis l'image d'origine, pas de placeholders
- Couleurs **exactes** : relevées dans les pixels de l'image (OpenCV), pas seulement estimées par l'IA
- Un fichier par composant : `components/header.html`, `css/components/header.css`. À l'export, les composants sont insérés dans `index.html`
- Vérifications automatiques en sortie : pas de `style=`, pas de couleur codée en dur hors `tokens.css`, pas de `<script>` autre que `bootstrap.bundle.js`, pas de domaine externe autre que le CDN jsDelivr de Bootstrap et de Bootstrap Icons
- Code formaté avec Prettier
- Structure du ZIP : voir SPEC.md § 2, étape 6

## Style de code (notre application)
- **TypeScript :** mode strict, jamais de `any`, `<script setup lang="ts">`, composables dans `app/composables/`.
- **Composants Vue :** noms en PascalCase, un composant par fichier, props typées avec `defineProps<...>()`. Interface en français, `@nuxtjs/i18n` installé pour ajouter l'anglais plus tard : pas de texte codé en dur dans les composants.
- **Python :** type hints partout, ruff + mypy sans erreur, Pydantic pour toutes les entrées et sorties.
- Petites fonctions, noms clairs, pas de code mort ni de code commenté.
- Secrets uniquement dans les variables d'environnement. Mettre à jour `.env.example` à chaque nouvelle variable.

## Méthode de travail
- **Avant une grosse modification :** propose un plan court (fichiers à créer ou modifier, risques), puis **attends ma validation**.
- Travaille **par petites étapes**. Chaque étape doit compiler, passer le lint et passer les tests.
- Écris des tests : pytest pour le pipeline IA (avec les images de `apps/worker/tests/fixtures/`), Vitest pour les routes serveur et les composables.
- En cas de doute sur une version ou l'API d'une librairie, **vérifie la documentation officielle**. Ne devine pas.
- Si une demande n'est pas claire ou si deux règles se contredisent, **pose la question**. N'invente pas.
- Les points encore ouverts sont dans SPEC.md § 9 : ne les tranche pas seul.
- L'équipe débute en Vue/Nuxt : explique brièvement les choix importants dans ton résumé.
- **Après chaque étape :** résume ce qui a changé, puis donne les commandes à lancer et le résultat attendu.

## Commandes
- `docker compose up -d` : PostgreSQL, Redis, RustFS (S3)
- `pnpm dev` : web (http://localhost:3000) + worker (http://localhost:8000)
- `pnpm build` · `pnpm lint` · `pnpm typecheck` · `pnpm test`
- `pnpm schema:gen` : régénérer les types depuis `ir.schema.json`
- `pnpm --filter web db:migrate` : migrations de la base de données

## Git
- Une branche par fonctionnalité : `feature/nom-court` (ou `fix/nom-court`)
- Commits conventionnels : `feat:`, `fix:`, `chore:`, `docs:`, `test:`
- Ne jamais commiter `.env` ni de clés API
