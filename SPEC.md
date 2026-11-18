# Cahier des charges — AI Design to Code Generator

> Document de référence du produit. Claude Code doit le lire avant toute tâche.
> Les points marqués **[À confirmer]** sont des hypothèses à valider par l'équipe.

---

## 1. Présentation du projet

Nous sommes une startup qui développe une plateforme SaaS basée sur l'intelligence artificielle.

La plateforme analyse automatiquement une image (capture d'écran, maquette ou design d'interface), **détecte ses différentes sections**, puis transforme chaque section sélectionnée en **code HTML, CSS et Bootstrap** propre et réutilisable, organisé en fichiers et dossiers.

**Utilisateurs cibles :** développeurs front-end, intégrateurs web, agences web, freelances. **[À confirmer]**

**Évolutions prévues (hors MVP) :**
- génération de thèmes e-commerce (PrestaShop, base thème Classic) ;
- import direct depuis Figma (API Figma) ;
- autres sorties (Tailwind, Vue, React).

---

## 2. Parcours utilisateur

### Étape 1 — Importer une image

L'utilisateur peut :
- importer une image **PNG, JPG ou WEBP** (glisser-déposer ou sélection de fichier) ;
- importer une capture d'écran de site web, y compris une page longue (scroll complet) ;
- importer un design complet d'interface ;
- visualiser l'image dans un espace de travail (zoom, déplacement).

**Règles :**
- taille maximale : 20 Mo **[À confirmer]** ;
- résolution maximale : 4000 × 16000 px **[À confirmer]** ;
- les images très hautes sont découpées automatiquement en tuiles pour l'analyse ;
- un message d'erreur clair s'affiche si le format ou la taille n'est pas valide.

### Étape 2 — Analyse intelligente par l'IA

Après l'import, l'IA analyse l'image et détecte automatiquement les parties de l'interface.

**Catégories de composants à détecter :**

| Catégorie | Exemples |
|---|---|
| Navigation | Header / Navbar, Sidebar, Footer, Breadcrumb |
| Contenu | Hero section, Banner, Section personnalisée |
| E-commerce | Product Card, Product List, Product Details, Product Gallery, Shopping Cart |
| Interaction | Popup / Modal, Formulaire, Bouton, Login / Register |

**Pour chaque zone détectée, l'IA renvoie :**
- une **catégorie** (liste ci-dessus, ou `custom`) ;
- un **nom** proposé (ex. `header`, `product-card`) ;
- une **position et des dimensions** (x, y, largeur, hauteur en pixels de l'image d'origine) ;
- un **score de confiance** (0 à 1) ;
- les **éléments enfants** principaux (logo, menu, bouton, image, texte…) ;
- les **design tokens** observés : couleurs, polices, tailles de texte, espacements, arrondis.

Le résultat est un **JSON validé par un schéma** (voir § 5). Un résultat invalide est relancé automatiquement (2 tentatives maximum).

**Objectif de durée :** analyse en moins de 30 secondes pour une page standard. **[À confirmer]**

### Étape 3 — Sélection et correction des composants

L'image s'affiche dans un **éditeur visuel interactif**. L'utilisateur peut :
- voir les zones détectées sous forme de **rectangles colorés par catégorie**, avec leur nom ;
- **sélectionner** une ou plusieurs sections ;
- **renommer** une section ;
- **changer la catégorie** d'une section ;
- **ajouter** une zone en la dessinant à la main ;
- **supprimer** une zone ;
- **déplacer et redimensionner** une zone pour corriger la détection de l'IA ;
- **prévisualiser** chaque composant individuellement (image recadrée) ;
- **annuler / rétablir** ses modifications.

Les corrections de l'utilisateur sont enregistrées : elles serviront à améliorer la détection plus tard.

### Étape 4 — Génération du code

Après validation de la sélection, l'IA génère le code de **chaque composant séparément**.

**Technologies de sortie :**
- **HTML5 sémantique** (`<header>`, `<nav>`, `<main>`, `<section>`, `<footer>`…) ;
- **Bootstrap 5.3** (grille, composants, classes utilitaires), chargé par CDN ou en local ;
- **CSS personnalisé** uniquement pour ce que Bootstrap ne couvre pas ;
- **JavaScript vanilla** pour les comportements (modal, panier, galerie, menu mobile), sans jQuery.

**Règles de qualité du code généré :**
- responsive (mobile, tablette, desktop) ;
- accessible : textes `alt`, attributs ARIA, contraste suffisant, navigation au clavier ;
- pas de styles inline ;
- couleurs et polices centralisées dans des **variables CSS** (`tokens.css`) ;
- noms de classes clairs et cohérents ;
- code formaté (Prettier) ;
- images remplacées par des placeholders ou recadrées depuis l'image d'origine.

**Contrôle qualité automatique :** chaque composant est affiché dans un navigateur headless, puis capturé et comparé à l'image d'origine. Un **score de similarité** est calculé, et la génération est relancée si le score est trop faible.

### Étape 5 — Prévisualisation et édition

L'utilisateur peut :
- voir le **rendu en direct** de chaque composant et de la page complète ;
- comparer **côte à côte** l'image d'origine et le rendu ;
- tester l'affichage **mobile / tablette / desktop** ;
- lire et modifier le code dans un éditeur (coloration syntaxique) ;
- **régénérer** un seul composant, avec une instruction facultative (ex. « bouton plus arrondi »).

### Étape 6 — Export

L'utilisateur télécharge un **fichier ZIP** avec cette structure :

```
mon-projet/
├── index.html                 # page qui assemble les composants
├── components/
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
├── js/
│   ├── main.js
│   └── components/
│       ├── cart.js
│       └── modal.js
├── assets/
│   └── images/
└── README.md                  # comment utiliser le code exporté
```

---

## 3. Fonctionnalités SaaS

- **Comptes utilisateurs :** inscription, connexion (email + Google), mot de passe oublié.
- **Projets :** liste des projets, historique des générations, suppression.
- **Abonnements / crédits :** plan gratuit limité, puis plans payants par crédits (Stripe). **[À confirmer]**
- **Tableau de bord admin :** utilisateurs, consommation, coûts IA, erreurs.
- **Langues de l'interface :** français et anglais. **[À confirmer]**

---

## 4. Périmètre du MVP (version 1)

**Inclus :**
1. Inscription et connexion
2. Import d'image + affichage dans l'espace de travail
3. Détection IA des sections
4. Éditeur de zones (sélection, renommage, ajout, suppression, redimensionnement)
5. Génération HTML + CSS + Bootstrap par composant
6. Prévisualisation + export ZIP

**Exclu du MVP :** paiements, éditeur de code avancé, Figma, thèmes PrestaShop, autres frameworks de sortie.

---

## 5. Architecture technique

| Couche | Technologie |
|---|---|
| Application web | **Nuxt 4 (Vue 3) + TypeScript** |
| Interface de l'application | Tailwind CSS + shadcn-vue, Pinia |
| Éditeur de zones | **Konva.js (vue-konva)** pour les rectangles interactifs sur l'image |
| Éditeur de code | Monaco Editor |
| Base de données | PostgreSQL + Drizzle ORM |
| Authentification | Better Auth |
| Service IA | **Python 3.12 + FastAPI + Celery + Redis** |
| Vision / génération | Modèle de vision (API Claude) avec sortie JSON structurée + OpenCV |
| Contrôle qualité | Playwright + comparaison d'images (SSIM) |
| Stockage | Compatible S3 (MinIO en local, Cloudflare R2 en production) |
| Monorepo / dev | pnpm + Turborepo, Docker Compose |

> Remarque : l'application elle-même utilise Tailwind pour son interface, mais le **code généré pour les utilisateurs** utilise **Bootstrap**. Ce sont deux choses différentes.

**Format central (IR) :** toute image est convertie en un JSON unique (sections, composants, positions, design tokens), défini dans `packages/schema/ir.schema.json`. Tous les générateurs partent de ce JSON : Bootstrap aujourd'hui, puis Tailwind, PrestaShop ou Figma plus tard, sans toucher au reste.

---

## 6. Exigences non fonctionnelles

- **Sécurité :** vérification du type réel des fichiers, taille limitée, URLs de téléchargement signées et temporaires, isolation des données entre utilisateurs.
- **Performance :** traitements longs en file d'attente, avec progression affichée en temps réel.
- **Coûts IA :** suivi du coût par génération, cache des résultats, images redimensionnées avant l'envoi à l'IA.
- **RGPD :** suppression des images à la demande et après 30 jours d'inactivité. **[À confirmer]**
- **Qualité :** tests automatiques pour chaque étape du pipeline, avec des images d'exemple.

---

## 7. Critères d'acceptation du MVP

- Sur 20 captures d'écran de test, au moins 80 % des sections principales (header, footer, hero, product card) sont détectées correctement. **[À confirmer]**
- Le ZIP exporté s'ouvre dans un navigateur sans erreur et s'affiche correctement en mobile et en desktop.
- Le score de similarité visuelle moyen est d'au moins 0,85. **[À confirmer]**
- Un nouvel utilisateur obtient son premier ZIP en moins de 5 minutes.