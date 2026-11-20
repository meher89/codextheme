# AI Design to Code Generator

Plateforme SaaS qui transforme une **image d'interface** (capture d'écran, maquette, design) en **code HTML5 + Bootstrap 5.3 + CSS**, découpé en composants réutilisables et organisé en fichiers et dossiers. Cible prioritaire : les agences et intégrateurs **e-commerce** (PrestaShop à moyen terme).

L'IA détecte automatiquement les sections de l'image (header, footer, hero, product card, product list, cart, modal…). L'utilisateur peut corriger les zones dans un éditeur visuel, puis télécharger le code généré en ZIP.

> 📄 Cahier des charges complet (référence, détails et critères d'acceptation) : [SPEC.md](./SPEC.md)
> 🤖 Règles pour Claude Code : [CLAUDE.md](./CLAUDE.md)
> 🚀 Prompts de démarrage : [START_PROMPT.md](./START_PROMPT.md)

---

## Fonctionnement

```
1. Import         2. Détection         3. Correction         4. Génération        5. Export
┌─────────┐      ┌─────────────┐      ┌──────────────┐      ┌──────────────┐     ┌────────┐
│  Image  │ ───► │ Job 1       │ ───► │ Éditeur      │ ───► │ Job 2        │ ──► │  ZIP   │
│ PNG/JPG │      │ Sections    │      │ visuel       │      │ HTML +       │     │        │
│  WEBP   │      │ (JSON, IR)  │      │ (rectangles) │      │ Bootstrap    │     │        │
└─────────┘      └─────────────┘      └──────────────┘      └──────────────┘     └────────┘
                  (worker)            (utilisateur)          (worker)
```

**Composants détectés :** Header / Navbar, Footer, Sidebar, Hero, Banner, Popup / Modal, Formulaire, Bouton, Login / Register, Product Card, Product List, Product Details, Product Gallery, Shopping Cart, sections personnalisées. **Priorité du MVP :** header, footer, hero, product card, product list, cart, modal.

**Limites du MVP :** image de 10 Mo maximum, 6 000 px de haut maximum (redimensionnée si plus large que 1 920 px), 10 pages gratuites par utilisateur et par mois, connexion Google uniquement, interface en français.

---

## Roadmap

| Phase | Objectif | Statut |
|---|---|---|
| 0a | Prototype IA réduit (`spike/`) sur 1 à 3 captures, fournisseur configurable (Gemini / Ollama gratuits, Claude) : premier résultat visible pour décider d'acheter des crédits Claude | 🚧 |
| 0b | Prototype complet sur 20 captures (15 e-commerce + 5 génériques) : précision des rectangles, coût et temps par page, score composite, prompt caching | ⏳ |
| 1 | Fondations : monorepo, Docker, connexion Google, upload présigné, file d'attente, Sentry. *L'analyse est encore simulée : le job se termine sans résultat visible.* | ✅ |
| 1b | Page d'inscription (acceptation des CGU) + Google | ⏳ |
| 2 | Job 1 : détection IA des sections → JSON validé, ajustement OpenCV | ⏳ |
| 3 | Parcours automatique : détection puis génération enchaînées, ZIP téléchargeable (l'éditeur de zones est reporté après le MVP) | 🚧 |
| 4 | Job 2 : tokens de page, génération HTML + Bootstrap par composant, vérifications automatiques | ⏳ |
| 5 | Prévisualisation sandbox (responsive, côte à côte), code en lecture seule, régénération avec consigne, export ZIP | ⏳ |
| 6 | Bêta utilisateurs (CGU, politique de confidentialité, DPA et hébergement décidés avant) | ⏳ |
| 7 | Paiements Stripe (crédits) | 🔜 |
| 8 | Thèmes PrestaShop (base Classic) | 🔜 |
| 9 | Import Figma (API Figma) | 🔜 |

**MVP = phases 0 à 5.** Les décisions encore ouvertes sont listées dans [SPEC.md § 9](./SPEC.md).

---

## Stack technique

| Couche | Technologie | Pourquoi |
|---|---|---|
| Application web | **Nuxt 4 (Vue 3) + TypeScript** | Interface, landing page (SEO) et API serveur dans un seul projet. Vue est facile à apprendre |
| Interface de l'app | **Tailwind CSS + shadcn-vue** | Rapide et entièrement personnalisable |
| État | **Pinia** | Store officiel de Vue |
| Validation | **Zod** | Valide les entrées de l'API et les réponses de l'IA |
| Éditeur de zones | **Konva.js (vue-konva)** | Rectangles interactifs sur l'image (déplacer, redimensionner) |
| Affichage du code | **Monaco Editor** (lecture seule dans le MVP) | Le même éditeur que VS Code : coloration, copie |
| Base de données | **PostgreSQL + Drizzle ORM** | Fiable. JSONB pour stocker le JSON de l'IA |
| Authentification | **Better Auth** (Google OAuth dans le MVP) | Gratuit, auto-hébergé, compatible Nuxt |
| Anti-abus | **Cloudflare Turnstile** | Limite les bots sur le plan gratuit |
| Suivi des erreurs | **Sentry** + logs structurés | Erreurs et coût par job visibles dès le MVP |
| Service IA | **Python 3.12 + FastAPI + Celery** | Les outils d'IA et d'image sont en Python |
| File d'attente | **Redis** | Traitements longs, nouvelles tentatives, limiteur de débit, cache |
| Vision / génération | **API Claude** (sortie JSON structurée) + **OpenCV** | Détection sans entraîner de modèle, rectangles recalés sur les bords |
| Contrôle qualité | **Playwright** + SSIM + comparaison de layout | Score composite, calculé hors ligne dans le MVP (banc d'évaluation, CI) |
| Stockage | **S3** (RustFS en local, Cloudflare R2 en production) | Images et ZIP. RustFS remplace MinIO, archivé en avril 2026 |
| Monorepo | **pnpm + Turborepo** | Code et types partagés |
| Environnement de dev | **Docker Compose** | Tout se lance en une commande |

> ⚠️ **Tailwind** sert à l'interface de **notre application**.
> **Bootstrap 5.3** (par CDN) est utilisé pour le **code généré pour nos utilisateurs**.

---

## Architecture

```
┌──────────────────┐   crée un job      ┌─────────────────────┐
│   Nuxt (web)     │ ─────────────────► │  FastAPI (worker)   │
│  interface + API │                    │        │            │
│  gère la base    │ ◄──── callback ─── │        ▼            │
└───┬────────┬─────┘  (signé, idempotent)│  Celery + Redis     │
    │        │                          │  file « llm »       │
    │        │ polling 2 s              │  Job 1 : détection  │
    ▼        ▼ (navigateur)             │  Job 2 : génération │
PostgreSQL  iframe sandbox              └─────────┬───────────┘
            (domaine séparé)                      ▼
                                         S3 / R2 / RustFS
                                  (clés préfixées par utilisateur)
```

**Principes :**
- **Un seul format central (IR)** : chaque image devient un JSON défini dans `packages/schema/ir.schema.json`, avec un champ `irVersion` et des migrations. Tous les générateurs partent de ce JSON.
- **Seule l'application Nuxt accède à la base de données.** Le worker renvoie ses résultats par un callback interne.
- **Le worker est sans état** : il lit et écrit sur S3 ; Redis ne sert qu'à la file, au limiteur et au cache.
- **Deux jobs séparés** : détection (Job 1), puis génération (Job 2) après la correction par l'utilisateur.
- **Deux files Celery** : `llm` (utilisée dans le MVP) et `render` (rendu Playwright, après le MVP), avec `visibility_timeout` configuré.
- **Callback fiable** : le résultat est écrit sur S3 **avant** le callback, qui est signé (horodatage + nonce), idempotent et relancé en cas d'échec.
- **Progression** : polling toutes les 2 secondes pendant un job.
- **Maîtrise des coûts IA** : budget d'appels par job, limiteur Redis, cache par hash d'image, prompt caching, quotas par utilisateur.
- **Le code généré est non fiable** : filtré à la sortie, puis affiché dans une iframe `sandbox` sur un domaine séparé avec une CSP stricte.
- **La génération se fait composant par composant**, ce qui améliore la qualité et permet de régénérer un seul composant.

---

## Pipeline IA (worker)

**Job 1 — Détection**
1. **Contrôle et prétraitement** : magic bytes, nombre de pixels, redimensionnement à 1 920 px de large
2. **Détection** : le modèle de vision renvoie les sections en JSON, validé par le schéma (2 relances maximum)
3. **Ajustement** : les rectangles sont recalés avec OpenCV sur les vrais bords

*Correction : l'utilisateur ajuste les zones dans l'éditeur (dans l'application, pas dans le worker).*

**Job 2 — Génération**
1. **Tokens de page** : produit `tokens.css` à partir des design tokens
2. **Génération** : un appel par composant (image recadrée + JSON + `tokens.css`) → HTML + Bootstrap + CSS
3. **Vérifications automatiques** : pas de `style=`, pas de couleur codée en dur, pas de script non autorisé, domaines limités au CDN Bootstrap ; relance avec l'erreur dans la limite du budget d'appels
4. **Export** : formatage Prettier → composants insérés dans `index.html` → ZIP → S3

**Contrôle qualité (hors ligne)** : le banc d'évaluation (`spike/`, puis CI) affiche le rendu avec Playwright et calcule le score composite (visuel + layout) sur les 20 captures de test.

---

## Code généré (exemple d'export)

```
mon-projet/
├── index.html              # page complète, composants insérés
├── components/             # sources, un fichier par composant
│   ├── header.html
│   ├── hero.html
│   ├── product-card.html
│   ├── product-list.html
│   ├── cart.html
│   ├── modal.html
│   └── footer.html
├── css/
│   ├── tokens.css          # variables : couleurs, polices, espacements
│   ├── main.css
│   └── components/*.css
├── assets/images/
└── README.md
```

Règles : HTML5 sémantique, Bootstrap 5.3 par CDN avec `bootstrap.bundle.js` pour les comportements (pas de JS sur mesure dans le MVP), classes BEM préfixées par composant, `var(--…)` obligatoire, responsive, accessible, aucun style inline.

---

## Structure du dépôt

```
.
├── apps/
│   ├── web/                     # Application Nuxt 4
│   │   ├── app/                 # pages, composants, composables, stores
│   │   └── server/              # routes API, base (Drizzle), auth
│   └── worker/                  # Python FastAPI + Celery
│       ├── app/
│       │   ├── api/             # routes FastAPI
│       │   ├── pipeline/        # preprocess, detect, tokens, generate, check, package
│       │   ├── generators/      # bootstrap/ (puis prestashop/, tailwind/…)
│       │   ├── llm/prompts/     # prompts versionnés (detect.v1.md…)
│       │   └── models/          # modèles Pydantic générés
│       └── tests/fixtures/      # images de test
├── packages/
│   └── schema/                  # ir.schema.json + types TS/Zod générés
├── spike/                       # phase 0 : prototype IA et banc d'évaluation
├── docker-compose.yml
├── turbo.json
├── pnpm-workspace.yaml
├── .env.example
├── SPEC.md                      # cahier des charges
├── CLAUDE.md                    # règles pour Claude Code
├── START_PROMPT.md              # prompts de démarrage
└── README.md
```

---

## Installation

### Prérequis
- Node.js 22+ et pnpm 12+
- Python 3.12+ et [uv](https://github.com/astral-sh/uv) (Windows : `winget install astral-sh.uv`)
- Docker Desktop
- Une clé API Anthropic ([console.anthropic.com](https://console.anthropic.com)) — à partir de la phase 2
- Un client OAuth Google (voir ci-dessous)
- Des clés Cloudflare Turnstile : les clés de test de `.env.example` suffisent en développement

### Client OAuth Google (connexion)

Sans lui, personne ne peut se connecter, même en local (il n'y a volontairement pas de connexion de secours).

1. [Console Google Cloud](https://console.cloud.google.com/) → créer ou choisir un projet.
2. **API et services → Écran de consentement OAuth** : type « Externe », s'ajouter comme utilisateur de test.
3. **Identifiants → Créer des identifiants → ID client OAuth**, type « Application Web ».
4. **URI de redirection autorisés** : `http://localhost:3000/api/auth/callback/google`
   (en production : `https://<domaine>/api/auth/callback/google`).
5. Copier l'ID et le secret dans `.env` : `GOOGLE_CLIENT_ID` et `GOOGLE_CLIENT_SECRET`.

Générer aussi des secrets aléatoires pour `BETTER_AUTH_SECRET` et `INTERNAL_CALLBACK_SECRET` :
`node -e "console.log(require('crypto').randomBytes(32).toString('base64url'))"`

### Démarrage

```bash
git clone <url-du-depot> ai-design-to-code
cd ai-design-to-code
cp .env.example .env              # remplir les clés
pnpm install
docker compose up -d              # PostgreSQL, Redis, RustFS (S3) + création du bucket
pnpm --filter web db:migrate
pnpm dev
```

- Application web : http://localhost:3000
- Worker (API) : http://localhost:8000/health doit répondre `{"status":"ok"}`. La documentation interactive de l'API est désactivée, car c'est une API interne
- RustFS (console du stockage) : http://localhost:9001 — identifiants : `S3_ACCESS_KEY` / `S3_SECRET_KEY` du `.env`

`docker compose ps` doit afficher `postgres`, `redis` et `s3` en état **healthy**, et `s3-init` en **Exited (0)** (il crée le bucket puis s'arrête).

`pnpm dev` lance trois processus : Nuxt, l'API du worker (uvicorn) et Celery. Sous Windows, Celery tourne en mode `threads`, car son mode par défaut n'y fonctionne pas. Le script de lancement le règle automatiquement.

**Port 8000 déjà utilisé** (par exemple par un serveur Symfony ou un autre projet) : mettre un autre port dans `WORKER_URL` du `.env`, par exemple `WORKER_URL=http://localhost:8001`. L'application web et le worker lisent tous les deux cette variable.

### Le worker seul (Python)

Il se trouve dans `apps/worker` et est géré avec [uv](https://docs.astral.sh/uv/). Lancer `uv sync` une fois pour installer ses dépendances.

| Commande (dans `apps/worker`) | Rôle |
|---|---|
| `uv run pytest` | Tests (pipeline, signature, API, tests croisés du schéma) |
| `uv run ruff check .` · `uv run ruff format .` | Lint et formatage |
| `uv run mypy .` | Vérification des types |

Fonctionnement d'un job :
1. L'application web envoie une demande signée sur `POST /jobs`.
2. Le worker la met en file Celery `llm`.
3. La tâche télécharge l'image, vérifie son type réel et sa taille, effectue le traitement, puis écrit le résultat sur S3.
4. Elle appelle ensuite `POST /api/internal/jobs/callback`. Ce callback est signé et relancé en cas d'échec.

**Détection (job 1) : branchée sur l'IA.** Le module `app/llm/` reprend le prototype `spike/` :
- fournisseur choisi par `AI_PROVIDER` (`fake` par défaut, gratuit et sans réseau) ;
- prompts versionnés dans `app/llm/prompts/` ;
- validation par les modèles Pydantic générés, avec 2 relances au plus ;
- recalage OpenCV ;
- budget d'appels par job (`AI_DETECTION_MAX_CALLS`) ;
- limiteur de débit Redis (`AI_REQUESTS_PER_MINUTE`) ;
- cache par hash d'image (7 jours).

Le coût en tokens et la version du prompt sont renvoyés au web avec le résultat.

En production (`APP_ENV=production`), le worker refuse `fake`, et refuse `gemini` ou `claude` sans `AI_PAID_PLAN=true` (SPEC.md § 7).

**Mode composants séparés.** Le web écrit la liste des images (`manifest.json`). Le worker les assemble les unes sous les autres (`composite.png`), puis analyse chaque composant (prompt `analyze.v1` : éléments et icônes). Les sections sont celles choisies par le client : il n'y a pas de découpage par l'IA.

**Couleurs et icônes.** Dans les deux modes, les couleurs de l'IA sont remplacées par les couleurs réellement présentes dans les pixels (OpenCV, `app/llm/palette.py`). Les icônes deviennent des **Bootstrap Icons**, vérifiées contre la liste officielle (`app/llm/data/bootstrap-icons.json`).

**Génération (job 2) : automatique.** Dès qu'une détection réussit, le web écrit l'IR sur S3 et lance la génération. Le worker fait :
- un appel par section (prompt `generate.v2`), avec vérification du code et 2 relances au plus ;
- le recadrage des images depuis la capture ;
- le budget `AI_GENERATION_MAX_CALLS` ;
- le formatage Prettier.

Il livre ensuite le ZIP de SPEC § 2, étape 6. Un composant refusé est listé dans le `README.md` du ZIP, sans bloquer les autres. Le client télécharge le ZIP depuis la page projet (`/api/projects/:id/export`, URL signée de 5 minutes).

### Variables d'environnement

La liste complète, commentée, est dans [.env.example](./.env.example). Les principales :

```
DATABASE_URL=postgres://app:app@localhost:5432/app
DATABASE_URL_TEST=postgres://app:app@localhost:5432/app_test
REDIS_URL=redis://localhost:6379/0
S3_ENDPOINT=http://localhost:9000
S3_BUCKET=designs
S3_ACCESS_KEY=devaccesskey
S3_SECRET_KEY=devsecretkey123
WORKER_URL=http://localhost:8000
WEB_URL=http://localhost:3000
INTERNAL_CALLBACK_SECRET=a-changer
BETTER_AUTH_SECRET=
BETTER_AUTH_URL=http://localhost:3000
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
NUXT_PUBLIC_TURNSTILE_SITE_KEY=1x00000000000000000000AA
TURNSTILE_SECRET_KEY=1x0000000000000000000000000000000AA
NUXT_PUBLIC_SENTRY_DSN=
PREVIEW_ORIGIN=http://localhost:3001
FREE_PAGES_PER_MONTH=10
AI_PROVIDER=fake                  # fake | gemini | ollama | claude
AI_MODEL=                         # vide = modèle par défaut du fournisseur
GEMINI_API_KEY=                   # offre gratuite : essais internes uniquement
OLLAMA_URL=http://localhost:11434
ANTHROPIC_API_KEY=
```

---

## Commandes

| Commande | Description |
|---|---|
| `pnpm dev` | Lance le web et le worker en mode développement |
| `pnpm build` | Compile toutes les applications |
| `pnpm lint` | ESLint (web) + ruff (worker) |
| `pnpm typecheck` | vue-tsc (web) + mypy (worker) |
| `pnpm test` | Vitest (web, schéma) + pytest (worker). Docker doit tourner : les tests web utilisent la base `app_test` |
| `pnpm --filter web test:e2e` | Tests de bout en bout contre l'application lancée avec `pnpm dev` |
| `pnpm schema:gen` | Régénère les types TS/Zod et Pydantic depuis `ir.schema.json` |
| `pnpm --filter web db:migrate` | Lance les migrations de la base |

---

## Comment vérifier

### 1. Vérifications automatiques (avant chaque commit)

Docker doit tourner (`docker compose up -d`).

```bash
pnpm lint        # → "Tasks: 2 successful" : ESLint, ruff
pnpm typecheck   # → "Tasks: 3 successful" : vue-tsc (tests compris), tsc, mypy
pnpm test        # → web 37, schéma 18, worker 58 tests réussis
pnpm format:check
```

| Groupe | Où | Ce qui est testé |
|---|---|---|
| web · unit | `apps/web/test/unit` | Signature des appels internes, quota (y compris les lancements simultanés), callback du worker (doublons, rejeu, IR invalide, résultat hors du dossier), règles d'import. Utilise la base `app_test`, migrée automatiquement |
| web · nuxt | `apps/web/test/nuxt` | Composables `useImageUpload` et `useJobPolling`, dans un environnement Nuxt simulé |
| schéma | `packages/schema/tests` | Exemples valides et invalides de l'IR |
| worker | `apps/worker/tests` | Contrôle des images, pipeline, callbacks relancés, API signée, tâche Celery, mêmes exemples d'IR que côté TypeScript (tests croisés) |

### 2. Tests de bout en bout (pile complète)

Dans un premier terminal :

```bash
docker compose up -d
pnpm dev
```

Dans un second terminal, une fois `celery@... ready.` affiché :

```bash
pnpm --filter web test:e2e      # → "Tests 16 passed"
```

Ces tests créent des utilisateurs temporaires dans la base de développement, puis les suppriment. Ils vérifient :
- l'import : isolation entre utilisateurs, URL présignée, captcha ;
- le parcours complet : analyse par le worker, IR enregistrée, quota décompté ;
- la sécurité du callback : signature, rejeu, doublons.

Pour viser d'autres ports : `E2E_BASE_URL=http://localhost:3002 WORKER_URL=http://localhost:8010 pnpm --filter web test:e2e`.

### 3. À la main, dans le navigateur

| # | Action | Résultat attendu |
|---|---|---|
| 1 | Ouvrir http://localhost:3000/dashboard sans être connecté | Redirection vers `/login` |
| 2 | Sur `/login`, attendre « Réussite » sur le widget Cloudflare, puis « Continuer avec Google » | Retour sur « Mes projets », avec votre nom en haut à droite |
| 3 | Regarder le badge du tableau de bord | « 0 / 10 pages ce mois-ci » |
| 4 | « Créer un projet », puis déposer un fichier PDF ou une image de plus de 10 Mo | Message d'erreur, rien n'est envoyé |
| 5 | Déposer une capture PNG, JPG ou WEBP, attendre le widget, puis « Importer et lancer l'analyse » | Barre d'envoi jusqu'à 100 %, puis page du projet |
| 6 | Suivre le statut du job | Étapes « récupération de l'image », « vérification », « analyse », « enregistrement », puis **Terminé** (100 %). Aucun résultat n'est encore affiché : l'analyse est simulée tant que l'IA n'est pas branchée (phase 2). C'est normal |
| 7 | Retour au tableau de bord | Projet « Terminé » ; quota « 1 / 10 » |
| 8 | Arrêter le worker (`Ctrl + C` sur `pnpm dev`, puis relancer seulement `pnpm --filter web dev`) et lancer une analyse | « Service d'analyse indisponible », page non décomptée |

Pour inspecter les données :
- **Base de données :** `pnpm --filter web db:studio`, avec les tables `jobs` (statut, IR, coût) et `processed_callbacks` (messages reçus du worker).
- **Stockage :** http://localhost:9001. L'image et le résultat se trouvent sous `users/<id>/projects/<projet>/`, et le résultat de chaque job dans `jobs/<job>/ir.json`.

### Problèmes fréquents

| Symptôme | Cause | Solution |
|---|---|---|
| « La connexion a échoué » sur `/login` | `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` vides **dans `.env`** (et non `.env.example`) | Les remplir, puis redémarrer le serveur |
| `redirect_uri_mismatch` chez Google | URI mal recopiée, ou réglage Google pas encore appliqué (jusqu'à quelques heures) | `http://localhost:3000/api/auth/callback/google`, puis patienter |
| « Accès bloqué » chez Google | Compte absent des utilisateurs de test | Écran de consentement OAuth → Utilisateurs de test |
| Le worker ne démarre pas : port 8000 occupé | Un autre serveur (Symfony…) utilise ce port | `WORKER_URL=http://localhost:8001` dans `.env` |
| `pnpm test` : « Base de test injoignable » | Docker arrêté | `docker compose up -d` |
| Le job reste « En attente » | Celery n'est pas lancé, ou Redis est arrêté | Vérifier `celery@... ready.` dans le terminal de `pnpm dev` |
| `uv` introuvable | Terminal ouvert avant l'installation de uv | Fermer et rouvrir VS Code |

---

## Conventions

- **Branches :** `feature/nom-court`, `fix/nom-court`
- **Commits conventionnels :** `feat:`, `fix:`, `chore:`, `docs:`, `test:`
- **Le schéma IR est le contrat :** on le modifie seulement dans `packages/schema` (en incrémentant `irVersion` si besoin, avec une migration), puis on lance `pnpm schema:gen`
- **Prompts IA versionnés :** chaque job enregistre la version du prompt utilisée
- **Tests :** chaque étape du pipeline est testée avec les images de `tests/fixtures/`
- **Secrets :** jamais dans le code ni dans git, uniquement dans `.env`

---

## Travailler avec Claude Code

1. Ouvrir le projet dans VS Code avec l'extension **Claude Code**.
2. Claude lit automatiquement `CLAUDE.md`, qui lui demande de lire `SPEC.md`.
3. Pour toute grosse tâche : **mode Plan** (Shift+Tab), puis validation du plan.
4. Une fonctionnalité = une session (`/clear`) = une branche git.
5. Citer la section du cahier des charges : *« Implémente SPEC.md § 2 étape 3 »*.

---

## Licence

Propriétaire. Tous droits réservés.
