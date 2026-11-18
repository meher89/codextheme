# Prompts de démarrage — AI Design to Code Generator

Collez ces prompts **un par un** dans Claude Code (VS Code), dans l'ordre.
Avant de commencer : `CLAUDE.md`, `SPEC.md` et `README.md` sont à la racine du projet.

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
Mets à jour SPEC.md avec mes réponses (retire les [À confirmer] qui sont réglés).
Applique aussi dans README.md et CLAUDE.md les améliorations que j'ai acceptées.
Montre-moi un résumé des changements, puis commite avec un message clair.
```

---

## PROMPT 2 — Prototype IA (Phase 0)

> Avant ce prompt : créez le dossier `spike/samples/`, ajoutez-y 10 à 20 captures
> d'écran de vrais sites (e-commerce, landing page, connexion, tableau de bord…),
> et préparez votre clé API Anthropic (console.anthropic.com).

```
Crée une branche feature/spike-ia.

Objectif : vérifier que l'IA détecte bien les sections d'une interface et génère
un bon code Bootstrap, AVANT de construire l'application. C'est un prototype :
code simple et lisible, sans architecture complexe.

Dans le dossier /spike, crée un projet Python (géré avec uv) qui contient :

1. detect.py
   - envoie chaque image de spike/samples à l'API Claude (modèle de vision) ;
   - demande les sections en JSON, selon SPEC.md § 2 étape 2 : catégorie, nom,
     x, y, largeur, hauteur, confiance, éléments enfants, design tokens ;
   - valide le JSON avec Pydantic ; si invalide, relance avec l'erreur (2 fois max) ;
   - dessine les rectangles avec leur nom sur une copie de l'image (spike/output/) ;
   - enregistre le JSON à côté de l'image.

2. generate.py
   - pour chaque section détectée : recadre l'image, puis demande à l'IA le code
     HTML5 + Bootstrap 5.3 + CSS selon les règles de CLAUDE.md ;
   - écrit un fichier par composant (components/header.html, css/components/header.css…) ;
   - crée un index.html qui assemble tous les composants.

3. compare.py
   - affiche le résultat avec Playwright, prend une capture d'écran ;
   - calcule un score de similarité (SSIM) avec l'image d'origine.

4. report.py
   - produit un tableau récapitulatif : image, nombre de sections détectées,
     temps, coût estimé, score de similarité.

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

✅ **Passez à la suite uniquement quand les résultats sont satisfaisants.**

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

2. docker-compose.yml : PostgreSQL 16, Redis 7, MinIO (bucket créé
   automatiquement), avec healthchecks.

3. packages/schema : première version de ir.schema.json (page → sections →
   éléments, positions, design tokens), basée sur le JSON validé dans le
   prototype /spike. Script schema:gen qui génère les types TypeScript + Zod et
   les modèles Pydantic. Ajoute un exemple de JSON.

4. apps/web : Nuxt 4 + TypeScript strict + Tailwind + shadcn-vue + Pinia.
   - Drizzle avec les tables users, projects, jobs (statut, clé de l'image,
     clé du ZIP, JSON IR en JSONB, version du prompt, score qualité, erreur, dates).
   - Better Auth (email + Google).
   - Pages : accueil, connexion / inscription, tableau de bord (liste des projets),
     nouveau projet (upload par glisser-déposer avec aperçu, PNG/JPG/WEBP,
     20 Mo max), détail du projet (statut du job en temps réel avec SSE).

5. Upload : URL S3 signée générée par Nuxt → le navigateur envoie l'image
   directement à MinIO → création du job → appel du worker POST /jobs.

6. apps/worker : FastAPI avec GET /health et POST /jobs. Tâche Celery
   process_job qui, pour l'instant, télécharge l'image, simule les étapes avec
   des mises à jour de progression, écrit un ZIP factice sur S3, puis appelle le
   callback interne signé de Nuxt.

7. Tests : un test Vitest pour l'API des jobs, un test pytest pour la tâche
   Celery. Ajoute une section « Comment vérifier » dans README.md.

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
| 2 | `Intègre le prototype /spike dans apps/worker (pipeline/detect.py) selon SPEC.md § 2 étape 2. Plan d'abord.` |
| 3 | `Construis l'éditeur visuel des zones avec vue-konva selon SPEC.md § 2 étape 3. Plan d'abord.` |
| 4 | `Intègre la génération Bootstrap et le contrôle qualité dans le worker selon SPEC.md § 2 étape 4. Plan d'abord.` |
| 5 | `Construis la prévisualisation et l'export ZIP selon SPEC.md § 2 étapes 5 et 6. Plan d'abord.` |
| 6 | `Relis tout le projet comme un expert sécurité et performance. Liste les problèmes par priorité, sans rien modifier.` |

---

## Phrases utiles à tout moment

- « Explique-moi ce fichier ligne par ligne, comme à un débutant en Vue. »
- « Donne-moi 3 solutions, compare-les dans un tableau, puis recommande-en une. »
- « Quel est le point faible de ce que tu viens de faire ? »
- « Lance les tests et corrige les erreurs. »
- « Vérifie dans la documentation officielle, ne te fie pas à ta mémoire. »
- « Commite ces changements avec un message clair. »