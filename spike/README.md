# Prototype IA (phase 0) — `spike/`

But : voir ce que l'IA fait sur **vos** captures (rectangles des sections, puis code
HTML + Bootstrap), mesurer le temps et le coût, et **décider d'acheter ou non des crédits Claude**.

Ce prototype est indépendant de l'application : pas de base de données, pas de connexion.
On lance trois commandes et on regarde les fichiers produits.

## 1. Choisir le fournisseur d'IA (dans le `.env` à la racine)

| `AI_PROVIDER` | Coût | Ce qu'il faut | Remarques |
|---|---|---|---|
| `fake` | 0 $ | rien | Réponses fixes : vérifie que tout fonctionne, ne mesure pas la qualité |
| `gemini` | 0 $ (offre gratuite) | `GEMINI_API_KEY` | **Recommandé pour commencer.** Clé gratuite sur https://aistudio.google.com → « Get API key ». Quelques requêtes par minute ; le script attend tout seul si le quota est atteint. ⚠️ Google peut réutiliser les données de l'offre gratuite : **uniquement vos propres captures de test, jamais des images de clients** |
| `ollama` | 0 $ (local) | Ollama installé + un modèle de vision | Privé, mais **très lent** sans carte graphique (plusieurs minutes par image) |
| `claude` | ≈ 0,35 $ / page (Sonnet 5.5) | `ANTHROPIC_API_KEY` + crédits | La cible du produit. `AI_MODEL=claude-opus-5-5` pour le modèle le plus précis (≈ 2 × plus cher) |

`AI_MODEL` vide = modèle par défaut : `gemini-3.8-flash`, `gemma4` (Ollama), `claude-sonnet-5-5`.

Exemple pour Gemini :

```
AI_PROVIDER=gemini
GEMINI_API_KEY=votre-clé
```

### Ollama (facultatif)

1. Installer Ollama : https://ollama.com/download (Windows : `OllamaSetup.exe`).
2. Télécharger un modèle de vision : `ollama pull gemma4` (plusieurs Go).
3. Dans `.env` : `AI_PROVIDER=ollama`.

## 2. Ajouter une capture

Mettez **une capture pleine page** (PNG, JPG ou WEBP) dans `spike/samples/`.

Faire une capture pleine page avec Chrome :
1. Ouvrir la page, puis `F12` (outils de développement).
2. `Ctrl + Maj + P`, taper **« full size screenshot »**, Entrée.
3. Le fichier PNG est téléchargé : le déplacer dans `spike/samples/`.

Les images de `samples/` ne partent jamais sur Git (voir `.gitignore`).

## 3. Lancer

Dans un terminal, depuis le dossier `spike` :

```bash
cd spike
uv run python detect.py      # 1. détecte les sections de chaque capture
uv run python generate.py    # 2. génère le code de chaque section
uv run python report.py      # 3. écrit le rapport chiffré (report.md)
```

On peut viser une seule image : `uv run python detect.py samples/accueil.png`, puis
`uv run python generate.py accueil`.

## 4. Regarder le résultat

| Fichier | Contenu |
|---|---|
| `output/<image>/overlay.png` | Votre capture avec les rectangles : **trait fin** = position donnée par l'IA, **trait épais** = position recalée par OpenCV |
| `output/<image>/site/index.html` | La page générée : **double-cliquez** pour l'ouvrir dans le navigateur et comparez avec la capture |
| `output/<image>/site/components/` | Le code HTML de chaque section (un fichier par composant) |
| `output/<image>/ir.json` | Le résultat de la détection, au format central du produit (IR) |
| `report.md` | Tableau : sections, temps, tokens, coût, relances |

## Comment ça marche

1. `detect.py` réduit l'image si besoin, l'envoie au modèle avec le prompt `prompts/detect.v1.md`,
   reçoit un JSON, le valide contre `packages/schema/ir.schema.json` (2 relances au plus avec la
   liste des erreurs), puis recale les rectangles sur les vrais bords avec OpenCV.
2. `generate.py` écrit `tokens.css` (couleurs, polices, tailles), puis fait **un appel par section** :
   capture recadrée + description + `tokens.css` → HTML + CSS. Le code est vérifié automatiquement
   (pas de `style=`, pas de couleur en dur, pas de JavaScript, pas d'URL externe, classes BEM
   préfixées) ; en cas d'écart, il est renvoyé au modèle avec l'erreur. Les logos et images sont
   recadrés depuis la capture (jamais de placeholders).
3. Pour améliorer les résultats : copier `prompts/detect.v1.md` en `detect.v2.md`, le modifier,
   changer `PROMPT_VERSION` dans `detect.py`, relancer et comparer les rapports.

## Vérifications

```bash
uv run pytest        # 33 tests, sans appel à l'IA (fournisseur simulé)
uv run ruff check .  # style
uv run mypy .        # types
```

Mesure de la précision (facultatif en phase 0a) : un fichier `samples/<image>.ref.json` avec les
rectangles dessinés à la main (`{"sections": [{"name": "header", "bbox": {"x": 0, "y": 0,
"width": 1920, "height": 120}}]}`) ajoute au rapport l'IoU avant / après OpenCV.
