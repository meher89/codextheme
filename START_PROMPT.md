# Prompts de démarrage — AI Design to Code Generator

Collez ces prompts **un par un** dans Claude Code (VS Code), dans l'ordre.
Avant de commencer : `CLAUDE.md`, `SPEC.md` et `README.md` sont à la racine du projet.
Les décisions du MVP et les questions encore ouvertes sont dans `SPEC.md` (§ 4 et § 9).

**Avant chaque prompt :**
- tapez `/clear` pour repartir d'une session propre ;
- activez le **mode Plan** (Shift+Tab) pour les prompts 1 et 3.

---

## PROMPT 1 — Vérifier que Claude a compris le projet

```
Tu es un architecte logiciel senior. Nous démarrons un nouveau projet SaaS.

Lis entièrement CLAUDE.md, SPEC.md et README.md.

1. Résume le projet en 10 lignes maximum pour que je vérifie que tu as bien compris.
2. Vérifie que les trois fichiers sont cohérents entre eux. Liste les contradictions.
3. Analyse l'architecture comme un expert exigeant : liste les risques, les points
   faibles et ce qui pourrait poser problème avec 1000 utilisateurs. Pour chaque
   point, propose une amélioration avec ses avantages et ses inconvénients.
4. Indique ce que tu retirerais du MVP pour aller plus vite.
5. Pose-moi au maximum 5 questions sur les points [À confirmer] de SPEC.md.

N'écris aucun code et ne modifie aucun fichier. Attends ma réponse.
```

**Ensuite :** répondez à ses questions, puis collez :

```
Mets à jour SPEC.md, README.md, CLAUDE.md et START_PROMPT.md avec mes décisions.
Retire les [À confirmer] réglés et garde les autres dans « Questions ouvertes ».
Montre-moi d'abord ton plan des modifications. Après ma validation, applique-les
et commite avec un message clair.
```

> ✅ Cette étape est faite : les décisions sont dans SPEC.md (voir § 9 pour les questions encore ouvertes).

---

## PROMPT 2 — Prototype IA (Phase 0)

> **Phase 0a (réduite) :** créez le dossier `spike/samples/` et ajoutez-y **au moins
> 1 capture**. Choisissez le fournisseur d'IA dans `.env` (`AI_PROVIDER`) : `gemini`
> (clé gratuite sur aistudio.google.com, essais internes uniquement), `ollama` (local),
> `claude` (clé sur console.anthropic.com, payant) ou `fake` (simulé, sans IA).
>
> **Phase 0b (complète) :** les 20 captures du jeu de test (15 pages e-commerce +
> 5 pages génériques : landing, connexion), une clé API Anthropic, et la référence
> dessinée à la main (`spike/samples/<image>.ref.json`) d'au moins 5 images.

```
Crée une branche feature/spike-ia.

Objectif : vérifier que l'IA détecte bien les sections d'une interface et génère
un bon code Bootstrap, AVANT de construire l'application. C'est un prototype :
code simple et lisible, sans architecture complexe.

Dans le dossier /spike, crée un projet Python (géré avec uv) qui contient :

1. detect.py
   - redimensionne l'image à 1 920 px de large si besoin (pas de tuiles) ;
   - envoie chaque image de spike/samples à l'API Claude (modèle de vision) ;
   - demande les sections en JSON, selon SPEC.md § 2 étape 2 : catégorie, nom,
     x, y, largeur, hauteur, confiance, éléments enfants, design tokens ;
   - valide le JSON avec Pydantic ; si invalide, relance avec l'erreur (2 fois max) ;
   - recale les rectangles sur les vrais bords avec OpenCV (garde les coordonnées
     avant et après pour comparer) ;
   - dessine les rectangles avec leur nom sur une copie de l'image (spike/output/) ;
   - enregistre le JSON à côté de l'image.

2. generate.py
   - étape préalable : produit tokens.css à partir des design tokens ;
   - pour chaque section détectée : recadre l'image, puis demande à l'IA le code
     HTML5 + Bootstrap 5.3 + CSS selon les règles de CLAUDE.md (var(--…) obligatoire,
     classes BEM préfixées, bootstrap.bundle.js seulement, pas de JS sur mesure,
     pas de placeholders) ;
   - vérifie la sortie (pas de style=, pas de couleur codée en dur, pas de script
     non autorisé) et relance avec l'erreur si besoin ;
   - écrit un fichier par composant (components/header.html, css/components/header.css…) ;
   - crée un index.html où les composants sont INSÉRÉS (pas chargés par fetch).

3. compare.py
   - affiche le résultat avec Playwright, prend une capture d'écran ;
   - calcule le score composite : SSIM (image réduite, niveaux de gris) + similarité
     de layout (boîtes du DOM vs éléments détectés) ;
   - mesure aussi l'IoU des rectangles avec les références .ref.json.

4. report.py
   - produit un tableau récapitulatif : image, nombre de sections détectées,
     IoU avant/après OpenCV, temps de détection et de génération, tokens et coût
     estimé (avec et sans prompt caching), relances nécessaires, score composite ;
   - propose un plafond de coût par page et une pondération du score composite.

Règles :
- les prompts envoyés à l'IA sont dans spike/prompts/detect.v1.md et generate.v1.md ;
- la clé API vient d'un fichier .env (ajoute .env au .gitignore, crée .env.example) ;
- vérifie dans la documentation officielle d'Anthropic le nom du modèle et la façon
  d'envoyer une image.

Commence par me montrer ton plan. Après ma validation, explique-moi étape par
étape comment installer et lancer le prototype (je débute en Python).
```

**Ensuite :** lancez le prototype, ouvrez `spike/output/` et regardez les rectangles et le code généré. Pour améliorer les résultats :

```
Voici les problèmes que je vois : [décrivez-les, ajoutez des captures].
Propose 3 façons d'améliorer la détection et la génération, compare-les
(qualité, coût, difficulté), puis applique la meilleure en créant detect.v2.md.
Relance le rapport et compare v1 et v2.
```

✅ **Passez à la suite uniquement quand les résultats sont satisfaisants.** À la fin de la phase 0, répondez aux questions Q2, Q3, Q4 et Q6 de SPEC.md § 9 (plafond de coût, score composite, seuil de détection, Celery ou arq).

---

## PROMPT 3 — Fondations de l'application (Phase 1)

```
Revenons sur la branche principale et crée la branche feature/fondations.

Construis la Phase 1 de la roadmap (README.md) : les fondations de l'application.
Pas encore de logique IA : le pipeline sera simulé.

ÉTAPE 1 — Plan (pas de code)
- Liste tous les dossiers et fichiers que tu vas créer.
- Explique brièvement chaque choix (l'équipe débute en Vue/Nuxt).
- Attends ma validation.

ÉTAPE 2 — Construction, dans cet ordre. Arrête-toi après CHAQUE point pour que
je teste, et donne-moi les commandes à lancer et le résultat attendu :

1. Monorepo : pnpm workspaces + Turborepo, scripts racine (dev, build, lint,
   typecheck, test), ESLint + Prettier, .editorconfig, .gitignore, .env.example.

2. docker-compose.yml : PostgreSQL 16, Redis 7, RustFS (stockage S3, bucket créé
   automatiquement), avec healthchecks.

3. packages/schema : première version de ir.schema.json (page → sections →
   éléments, positions, design tokens), basée sur le JSON validé dans le
   prototype /spike. Script schema:gen qui génère les types TypeScript + Zod et
   les modèles Pydantic. Ajoute un exemple de JSON.

4. apps/web : Nuxt 4 + TypeScript strict + Tailwind + shadcn-vue + Pinia +
   @nuxtjs/i18n (interface en français uniquement).
   - Drizzle avec les tables users, projects, jobs (type : detection ou generation,
     statut, clé de l'image, clé du ZIP, JSON IR en JSONB, irVersion, version du
     prompt, tokens consommés, coût, erreur, dates), usage mensuel (quota) et
     consentements (opt-in horodaté).
   - Better Auth avec Google OAuth uniquement.
   - Turnstile à l'inscription et au lancement d'un job ; quota de
     10 pages par mois vérifié côté serveur.
   - Sentry et logs structurés.
   - Pages : accueil, connexion Google, tableau de bord (liste des projets),
     nouveau projet (upload par glisser-déposer avec aperçu, PNG/JPG/WEBP,
     10 Mo max, case d'opt-in pour la conservation 12 mois), détail du projet
     (statut du job par polling toutes les 2 s).

5. Upload : URL S3 présignée PUT générée par Nuxt (clé préfixée par l'identifiant
   utilisateur) → le navigateur envoie l'image directement au stockage → confirmation
   → création du job → appel du worker POST /jobs. Contrôle d'accès sur chaque route.

6. apps/worker : FastAPI avec GET /health et POST /jobs. Tâche Celery
   process_job sur la file « llm » (visibility_timeout configuré) qui, pour
   l'instant, télécharge l'image, vérifie magic bytes et nombre de pixels, simule
   les étapes avec des mises à jour de progression, écrit un ZIP factice sur S3,
   puis appelle le callback interne de Nuxt : signé (horodatage + nonce),
   idempotent, relancé avec délai croissant. Le résultat est écrit sur S3 avant
   le callback.

7. Tests : un test Vitest pour l'API des jobs (dont le rejeu d'un callback et le
   dépassement de quota), un test pytest pour la tâche Celery. Ajoute une section
   « Comment vérifier » dans README.md.

Règles :
- respecte strictement CLAUDE.md ;
- utilise les dernières versions stables et vérifie la documentation officielle ;
- pas de « TODO » dans le code que je dois lancer (sauf le pipeline IA, hors périmètre) ;
- à la fin de chaque point : fichiers modifiés, commandes à lancer, résultat attendu,
  puis commit.
```

---

## Prompts suivants (une session chacun)

| Phase | Prompt court |
|---|---|
| 2 | `Intègre le prototype /spike dans apps/worker (Job 1, pipeline/detect.py) selon SPEC.md § 2 étape 2, avec le budget d'appels, le limiteur Redis, le cache par hash et le prompt caching. Plan d'abord.` |
| 3 | `Construis l'éditeur visuel des zones avec vue-konva selon SPEC.md § 2 étape 3 (périmètre MVP : sans sélection multiple ni aperçu recadré, avec annuler/rétablir). Plan d'abord.` |
| 4 | `Intègre la génération Bootstrap (Job 2) dans le worker selon SPEC.md § 2 étape 4 : tokens de page, vérifications automatiques de la sortie, pas de contrôle qualité en ligne. Plan d'abord.` |
| 5 | `Construis la prévisualisation sandbox (domaine séparé, CSP stricte), Monaco en lecture seule, la régénération avec consigne et l'export ZIP selon SPEC.md § 2 étapes 5 et 6. Plan d'abord.` |
| 6 | `Relis tout le projet comme un expert sécurité et performance. Liste les problèmes par priorité, sans rien modifier.` |

---

## Phrases utiles à tout moment

- « Explique-moi ce fichier ligne par ligne, comme à un débutant en Vue. »
- « Donne-moi 3 solutions, compare-les dans un tableau, puis recommande-en une. »
- « Quel est le point faible de ce que tu viens de faire ? »
- « Lance les tests et corrige les erreurs. »
- « Vérifie dans la documentation officielle, ne te fie pas à ta mémoire. »
- « Commite ces changements avec un message clair. »