# AI Design to Code Generator

Plateforme SaaS qui transforme une **image d'interface** (capture d'écran, maquette, design) en **code HTML5 + Bootstrap 5.3 + CSS + JavaScript**, découpé en composants réutilisables et organisé en fichiers et dossiers.

L'IA détecte automatiquement les sections de l'image (header, footer, hero, product card, modal, formulaire…). L'utilisateur peut corriger les zones dans un éditeur visuel, puis télécharger le code généré en ZIP.

> 📄 Cahier des charges complet : [SPEC.md](./SPEC.md)
> 🤖 Règles pour Claude Code : [CLAUDE.md](./CLAUDE.md)

---

## Fonctionnement

```
1. Import         2. Analyse IA        3. Correction         4. Génération        5. Export
┌─────────┐      ┌─────────────┐      ┌──────────────┐      ┌──────────────┐     ┌────────┐
│  Image  │ ───► │ Détection   │ ───► │ Éditeur      │ ───► │ HTML +       │ ──► │  ZIP   │
│ PNG/JPG │      │ des sections│      │ visuel       │      │ Bootstrap    │     │        │
│  WEBP   │      │ (JSON)      │      │ (rectangles) │      │ par composant│     │        │
└─────────┘      └─────────────┘      └──────────────┘      └──────────────┘     └────────┘
                                                                   │
                                                          contrôle qualité
                                                       (rendu + comparaison)
```

**Composants détectés :** Header / Navbar, Footer, Sidebar, Hero, Banner, Popup / Modal, Formulaire, Bouton, Login / Register, Product Card, Product List, Product Details, Product Gallery, Shopping Cart, sections personnalisées.

---

## Roadmap

| Phase | Objectif | Statut |
|---|---|---|
| 0 | Prototype IA : détection + génération sur 20 images de test | ⏳ |
| 1 | Fondations : monorepo, Docker, authentification, upload, file d'attente | ⏳ |
| 2 | Détection IA des sections → JSON validé | ⏳ |
| 3 | Éditeur visuel des zones (sélection, renommage, ajout, suppression, redimensionnement) | ⏳ |
| 4 | Génération HTML + Bootstrap par composant + contrôle qualité | ⏳ |
| 5 | Prévisualisation (responsive, côte à côte) + export ZIP | ⏳ |
| 6 | Bêta utilisateurs | ⏳ |
| 7 | Paiements Stripe (crédits) | 🔜 |
| 8 | Thèmes PrestaShop (base Classic) | 🔜 |
| 9 | Import Figma (API Figma) | 🔜 |

**MVP = phases 0 à 5.**

---

## Stack technique

| Couche | Technologie | Pourquoi |
|---|---|---|
| Application web | **Nuxt 4 (Vue 3) + TypeScript** | Interface, landing page (SEO) et API serveur dans un seul projet. Vue est facile à apprendre |
| Interface de l'app | **Tailwind CSS + shadcn-vue** | Rapide et entièrement personnalisable |
| État | **Pinia** | Store officiel de Vue |
| Validation | **Zod** | Valide les entrées de l'API et les réponses de l'IA |
| Éditeur de zones | **Konva.js (vue-konva)** | Rectangles interactifs sur l'image (déplacer, redimensionner) |
| Éditeur de code | **Monaco Editor** | Le même éditeur que VS Code |
| Base de données | **PostgreSQL + Drizzle ORM** | Fiable. JSONB pour stocker le JSON de l'IA |
| Authentification | **Better Auth** | Gratuit, auto-hébergé, compatible Nuxt |
| Service IA | **Python 3.12 + FastAPI + Celery** | Les outils d'IA et d'image sont en Python |
| File d'attente | **Redis** | Traitements longs, nouvelles tentatives, progression |
| Vision / génération | **API Claude** (sortie JSON structurée) + **OpenCV** | Détection sans entraîner de modèle |
| Contrôle qualité | **Playwright** + comparaison d'images (SSIM) | Score de qualité automatique |
| Stockage | **S3** (MinIO en local, Cloudflare R2 en production) | Images et ZIP |
| Monorepo | **pnpm + Turborepo** | Code et types partagés |
| Environnement de dev | **Docker Compose** | Tout se lance en une commande |

> ⚠️ **Tailwind** sert à l'interface de **notre application**.
> **Bootstrap 5.3** est utilisé pour le **code généré pour nos utilisateurs**.

---

## Architecture

```
┌──────────────────┐   crée un job      ┌─────────────────────┐
│   Nuxt (web)     │ ─────────────────► │  FastAPI (worker)   │
│  interface + API │                    │        │            │
│  gère la base    │ ◄──── callback ─── │        ▼            │
└────────┬─────────┘  (statut, résultat)│  Celery + Redis     │
         │                              │  détection → JSON → │
         ▼                              │  génération →       │
    PostgreSQL                          │  contrôle → ZIP     │
                                        └─────────┬───────────┘
                                                  ▼
                                         S3 / R2 / MinIO
```

**Principes :**
- **Un seul format central (IR)** : chaque image devient un JSON (sections, positions, design tokens) défini dans `packages/schema/ir.schema.json`. Tous les générateurs partent de ce JSON (Bootstrap aujourd'hui, PrestaShop ou Figma plus tard).
- **Seule l'application Nuxt accède à la base de données.** Le worker renvoie ses résultats par un callback interne signé.
- **Le worker est sans état** : il lit et écrit uniquement sur S3.
- **La génération se fait composant par composant**, ce qui améliore la qualité et permet de régénérer un seul composant.
- **La progression s'affiche en temps réel** (Server-Sent Events).

---

## Pipeline IA (worker)

1. **Prétraitement** : redimensionnement, découpage des images très hautes en tuiles
2. **Détection** : le modèle de vision renvoie les sections en JSON, validé par le schéma
3. **Correction** : l'utilisateur ajuste les zones dans l'éditeur
4. **Génération** : un appel par composant (image recadrée + JSON) → HTML + Bootstrap + CSS + JS
5. **Contrôle qualité** : Playwright affiche le rendu, le capture et le compare à l'original. Les composants faibles sont relancés
6. **Export** : formatage Prettier → dossier → ZIP → S3

---

## Code généré (exemple d'export)

```
mon-projet/
├── index.html
├── components/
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
├── js/
│   ├── main.js
│   └── components/*.js     # cart.js, modal.js… (JS vanilla, sans jQuery)
├── assets/images/
└── README.md
```

Règles : HTML5 sémantique, Bootstrap 5.3, responsive, accessible, aucun style inline.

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
│       │   ├── pipeline/        # preprocess, detect, generate, check, package
│       │   ├── generators/      # bootstrap/ (puis prestashop/, tailwind/…)
│       │   ├── llm/prompts/     # prompts versionnés (detect.v1.md…)
│       │   └── models/          # modèles Pydantic générés
│       └── tests/fixtures/      # images de test
├── packages/
│   └── schema/                  # ir.schema.json + types TS/Zod générés
├── spike/                       # prototypes et tests IA
├── docker-compose.yml
├── turbo.json
├── pnpm-workspace.yaml
├── .env.example
├── SPEC.md                      # cahier des charges
├── CLAUDE.md                    # règles pour Claude Code
└── README.md
```

---

## Installation

### Prérequis
- Node.js 22+ et pnpm 9+
- Python 3.12+ et [uv](https://github.com/astral-sh/uv)
- Docker Desktop
- Une clé API Anthropic ([console.anthropic.com](https://console.anthropic.com))

### Démarrage

```bash
git clone <url-du-depot> ai-design-to-code
cd ai-design-to-code
cp .env.example .env              # remplir les clés
pnpm install
docker compose up -d              # PostgreSQL, Redis, MinIO
pnpm --filter web db:migrate
pnpm dev
```

- Application web : http://localhost:3000
- Worker (API) : http://localhost:8000/docs
- MinIO (stockage) : http://localhost:9001

### Variables d'environnement principales

```
DATABASE_URL=postgres://app:app@localhost:5432/app
REDIS_URL=redis://localhost:6379
S3_ENDPOINT=http://localhost:9000
S3_BUCKET=designs
S3_ACCESS_KEY=minio
S3_SECRET_KEY=minio123
WORKER_URL=http://localhost:8000
INTERNAL_CALLBACK_SECRET=a-changer
ANTHROPIC_API_KEY=
BETTER_AUTH_SECRET=
```

---

## Commandes

| Commande | Description |
|---|---|
| `pnpm dev` | Lance le web et le worker en mode développement |
| `pnpm build` | Compile toutes les applications |
| `pnpm lint` | ESLint (web) + ruff (worker) |
| `pnpm typecheck` | vue-tsc (web) + mypy (worker) |
| `pnpm test` | Vitest (web) + pytest (worker) |
| `pnpm schema:gen` | Régénère les types TS/Zod et Pydantic depuis `ir.schema.json` |
| `pnpm --filter web db:migrate` | Lance les migrations de la base |

---

## Conventions

- **Branches :** `feature/nom-court`, `fix/nom-court`
- **Commits conventionnels :** `feat:`, `fix:`, `chore:`, `docs:`, `test:`
- **Le schéma IR est le contrat :** on le modifie seulement dans `packages/schema`, puis on lance `pnpm schema:gen`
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