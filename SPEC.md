# Cahier des charges — AI Design to Code Generator

> Document de référence du produit. Claude Code doit le lire avant toute tâche.
> Les points encore non décidés sont regroupés dans la section **§ 9 Questions ouvertes**.

---

## 1. Présentation du projet

Nous sommes une startup qui développe une plateforme SaaS basée sur l'intelligence artificielle.

La plateforme analyse automatiquement une image (capture d'écran, maquette ou design d'interface), **détecte ses différentes sections**, puis transforme chaque section sélectionnée en **code HTML, CSS et Bootstrap** propre et réutilisable, organisé en fichiers et dossiers.

**Utilisateurs cibles :** agences web et intégrateurs **e-commerce** en priorité, puis développeurs front-end et freelances. L'objectif à moyen terme est la génération de thèmes PrestaShop.

**Catégories prioritaires du MVP :** header, footer, hero, product card, product list, cart, modal. Les autres catégories sont détectées au mieux, sans engagement de qualité.

**Évolutions prévues (hors MVP) :**
- génération de thèmes e-commerce (PrestaShop, base thème Classic) ;
- import direct depuis Figma (API Figma) ;
- autres sorties (Tailwind, Vue, React) ;
- images très hautes avec découpage en tuiles ;
- JavaScript sur mesure (panier, galerie), édition du code, interface en anglais.

---

## 2. Parcours utilisateur

Le parcours repose sur **deux jobs asynchrones distincts** (voir § 5) :
- **Job 1 — Détection** : après l'import (étapes 1 et 2) ;
- **Job 2 — Génération** : après la validation des zones par l'utilisateur (étapes 4 et 5).

L'étape 3 (correction) est faite par l'utilisateur dans l'application, pas par le worker.

### Étape 1 — Importer une image

L'utilisateur choisit l'un des **deux modes** :
- **Page entière** : une capture d'écran de site web ou un design complet d'interface. L'IA la découpe en sections (étape 2).
- **Composants séparés** : **une image par composant**. Pour chaque image, il choisit le type dans une liste (en-tête, pied de page, panier, carte produit, fiche produit, liste de produits, carrousel, profil utilisateur, formulaire d'adresse, connexion, hero, fil d'Ariane, fenêtre modale) ou **« Autre »** avec un nom libre. **12 images au plus** par projet. Le nom choisi donne le nom des fichiers générés (`header.html`, `carousel.html`, `<nom libre>.html`). Pas de découpage par l'IA : le worker assemble les images les unes sous les autres, chacune devient une section.

Dans les deux modes : images **PNG, JPG ou WEBP** (glisser-déposer ou sélection de fichier).

**Règles (MVP) :**
- taille maximale : **10 Mo** ;
- hauteur maximale : **6 000 px** ; pas de découpage en tuiles ;
- les images plus larges que **1 920 px** sont redimensionnées (le ratio est conservé) ;
- le navigateur envoie l'image **directement au stockage S3** par une URL présignée **PUT** (Cloudflare R2 ne gère pas le POST présigné) ; le serveur ne fait pas transiter le fichier. Il signe le type et la taille annoncés (≤ 10 Mo), puis vérifie la taille réelle de l'objet à la confirmation et supprime tout fichier non conforme ;
- après l'envoi, le worker vérifie le **type réel** (magic bytes) et le **nombre de pixels** pour refuser les « bombes de décompression » ;
- un message d'erreur clair s'affiche si le format, la taille ou les dimensions ne sont pas valides.

### Étape 2 — Analyse intelligente par l'IA (Job 1 : détection)

Après l'import, l'IA analyse l'image et détecte automatiquement les parties de l'interface.

**Catégories de composants :**

| Catégorie | Exemples |
|---|---|
| Navigation | Header / Navbar, Sidebar, Footer, Breadcrumb |
| Contenu | Hero section, Banner, Section personnalisée |
| E-commerce | Product Card, Product List, Product Details, Product Gallery, Shopping Cart |
| Interaction | Popup / Modal, Formulaire, Bouton, Login / Register |

Catégories prioritaires : header, footer, hero, product card, product list, cart, modal.

**Pour chaque zone détectée, l'IA renvoie :**
- une **catégorie** (liste ci-dessus, ou `custom`) ;
- un **nom** proposé (ex. `header`, `product-card`) ;
- une **position et des dimensions** (x, y, largeur, hauteur en pixels de l'image **normalisée**, c'est-à-dire après redimensionnement) ;
- un **score de confiance** (0 à 1) ;
- les **éléments enfants** principaux (logo, menu, bouton, image, texte…) ;
- les **design tokens** observés : couleurs, polices, tailles de texte, espacements, arrondis.

**Ajustement des rectangles :** les coordonnées renvoyées par un modèle de vision sont approximatives. Le worker les **recale avec OpenCV** sur les vrais bords (séparations, changements de fond) avant d'enregistrer le résultat.

Le résultat est un **JSON validé par un schéma** (voir § 5). Un résultat invalide est relancé automatiquement avec le message d'erreur (2 tentatives maximum).

**Objectif de durée :** détection en **moins de 30 secondes** pour une page standard.

### Étape 3 — Sélection et correction des composants (après le MVP)

> **Décision du 20/11/2026 :** dans le MVP, le parcours est **entièrement automatique** : le client importe une image, la détection puis la génération s'enchaînent sans intervention, et il télécharge le ZIP complet. Le client voit les sections détectées (lecture seule) mais ne les corrige pas. L'éditeur ci-dessous est reporté après le MVP.

L'image s'affiche dans un **éditeur visuel interactif**. L'utilisateur peut :
- voir les zones détectées sous forme de **rectangles colorés par catégorie**, avec leur nom ;
- **sélectionner** une section ;
- **renommer** une section ;
- **changer la catégorie** d'une section ;
- **ajouter** une zone en la dessinant à la main ;
- **supprimer** une zone ;
- **déplacer et redimensionner** une zone pour corriger la détection de l'IA ;
- **annuler / rétablir** ses modifications.

**Hors MVP :** sélection multiple, aperçu recadré de chaque zone.

Les corrections sont toujours enregistrées sous forme d'**IR avant / après**. Elles ne servent à améliorer la détection que si l'utilisateur a donné son consentement (voir § 6, RGPD).

### Étape 4 — Génération du code (Job 2 : génération)

Après validation de la sélection, l'IA génère le code de **chaque composant séparément**.

**Ordre du job :**
1. **Tokens de page** : une étape préalable produit `tokens.css` à partir des design tokens de l'IR. Ce fichier est transmis à chaque génération de composant ;
2. **Composants** : un appel par composant (image recadrée + JSON de la section + `tokens.css`) ;
3. **Vérifications automatiques** (voir ci-dessous) ;
4. **Assemblage** et export.

**Technologies de sortie (MVP) :**
- **HTML5 sémantique** (`<header>`, `<nav>`, `<main>`, `<section>`, `<footer>`…) ;
- **Bootstrap 5.3** (grille, composants, classes utilitaires), chargé par **CDN** (un fichier local en option viendra plus tard) ;
- **CSS personnalisé** uniquement pour ce que Bootstrap ne couvre pas ;
- **`bootstrap.bundle.js` uniquement** pour les comportements (modal, menu mobile, collapse, carousel). **Aucun JavaScript sur mesure dans le MVP.**

**Règles de qualité du code généré :**
- responsive (mobile, tablette, desktop) ;
- accessible : textes `alt`, attributs ARIA, contraste suffisant, navigation au clavier ;
- pas de styles inline ;
- couleurs, polices et espacements **uniquement** via des variables CSS `var(--…)` définies dans `tokens.css` ;
- classes personnalisées **préfixées par le composant** (BEM : `.header__logo`, `.product-card__price`) pour éviter les collisions ;
- code formaté (Prettier) ;
- images **recadrées depuis l'image d'origine** (pas de placeholders).

**Vérifications automatiques de la sortie :**
- aucun attribut `style=` ;
- aucune couleur codée en dur en dehors de `tokens.css` ;
- aucune balise `<script>` autre que `bootstrap.bundle.js` ;
- aucun domaine externe autre que le CDN Bootstrap autorisé.

Si une vérification échoue, le composant est relancé avec le message d'erreur (dans la limite du budget d'appels du job, voir § 5).

**Contrôle qualité (hors ligne dans le MVP) :** le score composite est calculé par un **banc d'évaluation** (phase 0, puis en intégration continue sur les 20 captures de test), pas dans le parcours utilisateur. Playwright ne tourne donc pas en production dans le MVP.
- **Score composite** = similarité visuelle (SSIM sur image réduite en niveaux de gris) **+** similarité de layout (boîtes du DOM comparées aux éléments détectés). Pondération à fixer après la phase 0 (voir § 9).
- Il est mesuré **sans placeholders**.
- Le contrôle qualité en ligne (rendu, score affiché à l'utilisateur, **1 relance automatique maximum**) est prévu après le MVP, avec une file `render` dédiée.

**Objectif de durée :** génération complète en **moins de 2 minutes**.

### Étape 5 — Prévisualisation et code

L'utilisateur peut :
- voir le **rendu en direct** de chaque composant et de la page complète ;
- comparer **côte à côte** l'image d'origine et le rendu ;
- tester l'affichage **mobile / tablette / desktop** ;
- lire le code dans **Monaco en lecture seule** (coloration syntaxique, bouton copier) ;
- **régénérer** un seul composant, avec une instruction facultative (ex. « bouton plus arrondi »).

**Sécurité de la prévisualisation :** le code généré est du contenu non fiable. Il est affiché dans une **iframe `sandbox` sans `allow-same-origin`**, servie depuis un **domaine séparé** de l'application, avec une **CSP stricte** (seul le CDN Bootstrap est autorisé).

### Étape 6 — Export

L'utilisateur télécharge un **fichier ZIP** avec cette structure. À l'export, les composants sont **insérés directement dans `index.html`** (le ZIP s'ouvre donc en `file://` sans erreur) ; le dossier `components/` conserve les sources de chaque composant.

```
mon-projet/
├── index.html                 # page complète, composants insérés
├── components/                # sources : un fichier par composant
│   ├── header.html
│   ├── footer.html
│   ├── hero.html
│   ├── product-card.html
│   ├── product-list.html
│   ├── cart.html
│   └── modal.html
├── css/
│   ├── tokens.css             # variables : couleurs, polices, espacements
│   ├── main.css
│   └── components/
│       ├── header.css
│       └── ...
├── assets/
│   └── images/
└── README.md                  # comment utiliser le code exporté
```

Pas de dossier `js/` dans le MVP : seul `bootstrap.bundle.js` (CDN) est utilisé.

---

## 3. Fonctionnalités SaaS

**Dans le MVP :**
- **Comptes utilisateurs :** connexion avec **Google (OAuth) uniquement**.
  - **Inscription** : une page « Créer un compte » où le client accepte les CGU et la politique de confidentialité (case obligatoire, non cochée par défaut), puis continue avec Google. Le compte est créé au retour de Google.
  - **Connexion** : la page « Se connecter » propose Google directement, avec un lien vers l'inscription.
  - L'acceptation des CGU est **enregistrée côté serveur** (version du document et date). Un utilisateur connecté qui n'a pas accepté la version en vigueur est redirigé vers une page d'acceptation avant d'utiliser l'application, y compris quand les CGU changent.
- **Projets :** liste des projets, historique des générations, suppression.
- **Quota gratuit :** **10 pages par utilisateur et par mois**, vérifié côté serveur. Mode page entière : 1 capture = 1 page. Mode composants séparés : **1 image = 1 page** (un projet de 4 composants consomme 4 pages).
- **Anti-abus :** Cloudflare Turnstile à l'inscription et au lancement d'un job.
- **Langue de l'interface :** français. `@nuxtjs/i18n` est installé dès le départ pour ajouter l'anglais plus tard.
- **Suivi :** coût en tokens enregistré pour chaque job ; Sentry et logs structurés. Pas de tableau de bord admin : les requêtes SQL et Sentry suffisent.

**Après le MVP :**
- inscription par e-mail et mot de passe, mot de passe oublié (nécessite un service d'envoi d'e-mails) ;
- plans payants par crédits (Stripe) ;
- tableau de bord admin ;
- interface en anglais.

---

## 4. Périmètre du MVP (version 1)

**Inclus :**
1. Connexion Google
2. Import d'image (10 Mo, 6 000 px de haut) + affichage dans l'espace de travail
3. Détection IA des sections (Job 1)
4. Affichage des sections détectées (lecture seule) ; la génération démarre **automatiquement** à la fin de la détection
5. Génération HTML + CSS + Bootstrap par composant (Job 2), avec `bootstrap.bundle.js` pour les comportements, livrée en ZIP
6. Prévisualisation sandbox + régénération d'un composant avec consigne + code en lecture seule + export ZIP
7. Quotas par utilisateur, Turnstile, Sentry, enregistrement du coût par job

**Exclu du MVP :** éditeur de zones (correction par le client), paiements, édition du code, JavaScript sur mesure, découpage en tuiles, Figma, thèmes PrestaShop, autres frameworks de sortie, tableau de bord admin, interface en anglais, contrôle qualité en ligne, e-mail + mot de passe, SSE.

### Phase 0 — Prototype (dossier `spike/`)

Objectif : valider la faisabilité **avant** de construire l'application.

La phase 0 se fait en deux temps, pour limiter les coûts :

| | **Phase 0a — réduite (en cours)** | **Phase 0b — complète** |
|---|---|---|
| Images | 1 à 3 captures | 20 captures (ci-dessous) |
| Fournisseur d'IA | Configurable : Gemini (offre gratuite) ou Ollama (local) pour les essais, Claude si des crédits sont achetés | Claude (un ou plusieurs modèles comparés) |
| Références dessinées à la main | Facultatives | Au moins 5 |
| Résultat attendu | Voir un premier résultat (rectangles + code) pour **décider d'acheter ou non des crédits Claude** | Les chiffres qui tranchent Q2, Q3, Q4 et Q6 |

Les résultats de la phase 0a sont indicatifs : un modèle gratuit ou local ne prédit pas la qualité de Claude.

**Jeu de test (phase 0b) :** 20 captures fournies par l'équipe : **15 pages e-commerce + 5 pages génériques** (landing, connexion).

**À mesurer :**
- la **précision des rectangles** (IoU, recouvrement avec une référence dessinée à la main), avant et après l'ajustement OpenCV ;
- la **fiabilité du JSON** (taux de réponses invalides, nombre de relances) ;
- le **temps** de détection et de génération ;
- le **coût en tokens** par page (sert à fixer le plafond de coût par page) ;
- le **score composite** (visuel + layout), sans placeholders ;
- l'effet du **prompt caching**.

**Sortie de la phase 0 :** un rapport chiffré, les valeurs du plafond de coût par page et de la pondération du score composite, et la décision de garder ou non Celery (réévaluation face à arq).

---

## 5. Architecture technique

| Couche | Technologie |
|---|---|
| Application web | **Nuxt 4 (Vue 3) + TypeScript** |
| Interface de l'application | Tailwind CSS + shadcn-vue, Pinia, Zod |
| Éditeur de zones | **Konva.js (vue-konva)** pour les rectangles interactifs sur l'image |
| Affichage du code | Monaco Editor (lecture seule dans le MVP) |
| Base de données | PostgreSQL + Drizzle ORM |
| Authentification | Better Auth (Google OAuth dans le MVP) |
| Service IA | **Python 3.12 + FastAPI + Celery + Redis** |
| Vision / génération | Modèle de vision avec sortie JSON structurée + OpenCV. Fournisseur configurable (`AI_PROVIDER`) : Claude en cible ; Gemini (offre gratuite), Ollama (local) ou `fake` (simulé) pour les essais |
| Contrôle qualité (hors ligne) | Playwright + SSIM + comparaison de layout, dans `spike/` puis en CI |
| Stockage | Compatible S3 (RustFS en local, Cloudflare R2 en production) |
| Anti-abus / suivi | Cloudflare Turnstile, Sentry, logs structurés |
| Monorepo / dev | pnpm + Turborepo, Docker Compose |

> Remarque : l'application elle-même utilise Tailwind pour son interface, mais le **code généré pour les utilisateurs** utilise **Bootstrap**. Ce sont deux choses différentes.

**Format central (IR) :** toute image est convertie en un JSON unique (sections, composants, positions, design tokens), défini dans `packages/schema/ir.schema.json`. Tous les générateurs partent de ce JSON : Bootstrap aujourd'hui, puis Tailwind, PrestaShop ou Figma plus tard, sans toucher au reste.
- Chaque IR porte un champ **`irVersion`**. Des fonctions de migration font évoluer les IR déjà stockés.
- Le schéma se limite aux fonctionnalités de JSON Schema comprises par les deux générateurs (TS/Zod et Pydantic).
- Des **tests croisés** vérifient que les types TS et Python acceptent et refusent les mêmes exemples.

**Jobs et files :**
- **Job 1 (détection)** et **Job 2 (génération)** sont deux jobs distincts, avec leurs propres statuts.
- Celery utilise **deux files** : `llm` (appels à l'API, forte concurrence, attente réseau) et `render` (rendu Playwright, faible concurrence, isolée). Dans le MVP, seule la file `llm` est utilisée ; `render` sert au banc d'évaluation et au contrôle qualité en ligne futur.
- `visibility_timeout` de Redis configuré pour dépasser la durée maximale d'un job, afin d'éviter les exécutions en double.
- Après la phase 0, on réévalue arq.

**Maîtrise des appels IA :**
- **budget d'appels par job** : nombre maximum d'appels, toutes causes de relance confondues ;
- **limiteur de débit global** dans Redis ;
- **cache par hash** de l'image ;
- **prompt caching** sur les prompts système ;
- prompts versionnés ; la version utilisée est enregistrée pour chaque job.

**Communication worker ↔ application :**
- le résultat est **toujours écrit sur S3 avant** le callback ;
- le callback interne est **signé** (horodatage + nonce), **idempotent** (clé : id du job + étape) et **relancé** avec un délai croissant en cas d'échec ;
- le navigateur suit la progression par **polling toutes les 2 secondes** pendant un job.

---

## 6. Exigences non fonctionnelles

- **Sécurité :**
  - vérification du type réel des fichiers (magic bytes) et du nombre de pixels, taille limitée ;
  - upload par URL présignée, URLs de téléchargement signées et temporaires ;
  - **clés S3 préfixées par l'identifiant utilisateur**, contrôle d'accès sur chaque route ;
  - prévisualisation en iframe sandbox sur domaine séparé, CSP stricte ;
  - sortie de l'IA filtrée (voir § 2, étape 4) : le code généré est traité comme non fiable ;
  - protection contre l'injection de prompt : le texte présent dans l'image ne peut jamais faire exécuter ou charger autre chose que le contenu autorisé.
- **Performance :** traitements longs en file d'attente, avec progression par polling ; détection < 30 s, génération < 2 min.
- **Coûts IA :** coût en tokens enregistré par job, budget d'appels par job, quotas, cache par hash, prompt caching, images redimensionnées avant l'envoi à l'IA.
- **Observabilité :** Sentry, logs structurés, tokens et coût par job enregistrés dès le MVP.
- **RGPD :**
  - **avec consentement explicite (opt-in)** : images et corrections conservées **12 mois** pour améliorer la détection ;
  - **sans consentement** : suppression des images après **30 jours** ;
  - suppression à la demande dans tous les cas.
- **Qualité :** tests automatiques pour chaque étape du pipeline, avec des images d'exemple.

---

## 7. Juridique

À rédiger avant la bêta :
- **Conditions générales d'utilisation (CGU)** : droits de l'utilisateur sur les images importées (captures de sites tiers, droit d'auteur), usage du code généré, limites de responsabilité.
- **Politique de confidentialité** : données collectées, durées de conservation (30 jours / 12 mois), envoi des images à un fournisseur d'IA situé hors de l'UE, droits RGPD.
- **DPA (accords de traitement des données)** avec les sous-traitants : Anthropic, hébergeur, Cloudflare (stockage R2 et anti-robots Turnstile, dont le script est chargé dans le navigateur), Google (connexion OAuth), Sentry (configuré sans données personnelles).
- **Recueil du consentement** : case d'opt-in explicite, non cochée par défaut, retirable à tout moment, avec trace horodatée en base.
- **Offres gratuites des fournisseurs d'IA** : leurs conditions autorisent souvent la réutilisation des données envoyées (entraînement, relecture humaine). Elles sont réservées aux **essais internes** avec nos propres captures, **jamais** aux images des clients. En production, seul un fournisseur payant avec un DPA est autorisé.

---

## 8. Critères d'acceptation du MVP

Mesurés sur les **20 captures de test** (15 e-commerce + 5 génériques) fournies par l'équipe :

- Au moins **80 % des sections prioritaires** (header, footer, hero, product card, product list, cart, modal) sont détectées correctement. Seuil proposé, à valider après la phase 0.
- Le ZIP exporté s'ouvre en `file://` dans un navigateur sans erreur et s'affiche correctement en mobile et en desktop.
- Le **score composite** moyen (visuel + layout, sans placeholders) atteint le seuil fixé après la phase 0.
- Détection en **moins de 30 s** et génération complète en **moins de 2 min** pour une page standard.
- Un nouvel utilisateur obtient son premier ZIP en moins de 5 minutes.
- Aucune vérification automatique de la sortie n'échoue dans le ZIP livré (pas de `style=`, pas de couleur codée en dur, pas de script non autorisé).

---

## 9. Questions ouvertes

| # | Question | À décider |
|---|---|---|
| Q1 | **Hébergement de production.** Playwright et Celery imposent des conteneurs persistants ; Nuxt avec polling convient à un hébergement classique. | Avant la bêta |
| Q2 | **Plafond de coût IA par page.** | Après la phase 0 (mesure) |
| Q3 | **Seuil et pondération du score composite** (visuel / layout). | Après la phase 0 |
| Q4 | **Seuil de détection de 80 %** : le confirmer ou l'ajuster. | Après la phase 0 |
| Q5 | **Prix et paliers des plans payants** (crédits). | Avant la phase 7 |
| Q6 | **Celery ou arq** pour le worker. | Après la phase 0 |
| Q7 | **Service d'envoi d'e-mails** (si on ajoute l'e-mail + mot de passe). | Après le MVP |
| Q8 | **Remboursement du quota quand un job échoue.** Aujourd'hui, la page est rendue seulement si le worker est injoignable. Faut-il la rendre aussi en cas d'erreur interne (`internal_error`, notre faute) ? Et pour une image refusée (`invalid_image`, `image_too_large`) ? | Avant la bêta |
| Q9 | **Pages très hautes.** Les modèles de vision réduisent l'image (Claude : 2 576 px max sur le grand côté) : une page de 1 920 × 6 000 px est vue à environ 824 px de large. Faut-il un découpage en tuiles malgré l'exclusion du MVP ? | Après la phase 0 (mesure) |
| Q10 | **Fournisseur d'IA en production** (Claude, ou autre). | Après la phase 0a |
