# Rapport de la phase 0

Généré le 2026-11-19 par `report.py`. Coût = équivalent au tarif payant (0 $ réellement payé sur une offre gratuite ou en local).

| Image | Fournisseur / modèle | Taille (envoyée) | Sections | IoU avant → après | Détection | Composants | Génération | Tokens (entrée / sortie / cache) | Coût |
|---|---|---|---|---|---|---|---|---|---|
| image.png | gemini / gemini-3.5-flash-lite | 1902×382 (1902×382) | 2 | pas de réf. | 4.54 s, 0 relance(s) | 1/2 | 18.0 s, 3 relance(s) | 11876 / 7335 / 0 | — |

## Synthèse

- Pages analysées : 1

## Erreurs ayant provoqué des relances (extrait)

- classe « .nav-link » : les classes personnalisées commencent par « header »
- URL externe interdite : http://www.w3.org/2000/svg
- URL externe interdite : http://www.w3.org/2000/svg
- classe « .btn-accent » : les classes personnalisées commencent par « header »
- classe « .btn-secondary » : les classes personnalisées commencent par « header »

## À regarder à l'œil

- `output/<image>/overlay.png` : rectangles du modèle (trait fin), recalés par OpenCV (épais).
- `output/<image>/site/index.html` : la page générée, à comparer avec la capture.
