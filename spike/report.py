"""Rapport chiffré de la phase 0 : spike/report.md.

    uv run python report.py

Rassemble les mesures de detect.py et generate.py pour chaque image analysée.
"""

import sys
from datetime import date
from typing import Any

from common.config import OUTPUT_DIR, SPIKE_DIR
from common.console import use_utf8_output
from common.output import read_json

REPORT_PATH = SPIKE_DIR / "report.md"


def _money(value: float | None) -> str:
    return "—" if value is None else f"{value:.4f} $"


def _sum_costs(calls: list[dict[str, Any]]) -> float | None:
    costs = [call["cost_usd"] for call in calls]
    return None if any(cost is None for cost in costs) else round(sum(costs), 6)


def _row(folder_name: str) -> dict[str, Any] | None:
    folder = OUTPUT_DIR / folder_name
    detection_path = folder / "detection.json"
    if not detection_path.exists():
        return None
    detection = read_json(detection_path)
    generation_path = folder / "generation.json"
    generation = read_json(generation_path) if generation_path.exists() else None
    calls = [detection["call"], *(generation["calls"] if generation else [])]
    gen_calls = generation["calls"] if generation else []
    return {
        "image": detection["image"],
        "provider": f"{detection['call']['provider']} / {detection['call']['model']}",
        "size": "×".join(str(v) for v in detection["normalizedSize"]),
        "sent": "×".join(str(v) for v in detection["sentToModel"]),
        "sections": detection["sectionCount"],
        "iou": detection["iou"],
        "detectSeconds": detection["call"]["seconds"],
        "detectRetries": detection["call"]["attempts"] - 1,
        "generated": f"{generation['generated']}/{generation['componentCount']}" if generation else "—",
        "generateSeconds": round(sum(c["seconds"] for c in gen_calls), 1),
        "generateRetries": sum(c["attempts"] - 1 for c in gen_calls),
        "inputTokens": sum(c["input_tokens"] for c in calls),
        "outputTokens": sum(c["output_tokens"] for c in calls),
        "cachedTokens": sum(c["cached_input_tokens"] for c in calls),
        "cost": _sum_costs(calls),
        "errors": [e for c in calls for attempt in c["errors"] for e in attempt][:5],
    }


def build_report(rows: list[dict[str, Any]]) -> str:
    lines = [
        "# Rapport de la phase 0",
        "",
        f"Généré le {date.today().isoformat()} par `report.py`. "
        "Coût = équivalent au tarif payant (0 $ réellement payé sur une offre gratuite ou en local).",
        "",
        "| Image | Fournisseur / modèle | Taille (envoyée) | Sections | IoU avant → après | "
        "Détection | Composants | Génération | Tokens (entrée / sortie / cache) | Coût |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        iou = f"{row['iou']['before']} → {row['iou']['after']}" if row["iou"] else "pas de réf."
        lines.append(
            f"| {row['image']} | {row['provider']} | {row['size']} ({row['sent']}) | {row['sections']} | "
            f"{iou} | {row['detectSeconds']} s, {row['detectRetries']} relance(s) | {row['generated']} | "
            f"{row['generateSeconds']} s, {row['generateRetries']} relance(s) | "
            f"{row['inputTokens']} / {row['outputTokens']} / {row['cachedTokens']} | {_money(row['cost'])} |"
        )
    costs = [row["cost"] for row in rows if row["cost"] is not None]
    lines += ["", "## Synthèse", ""]
    if costs:
        lines.append(f"- Coût moyen par page (équivalent payant) : **{sum(costs) / len(costs):.4f} $**")
    lines.append(f"- Pages analysées : {len(rows)}")
    errors = [error for row in rows for error in row["errors"]]
    if errors:
        lines += ["", "## Erreurs ayant provoqué des relances (extrait)", ""]
        lines += [f"- {error}" for error in errors[:15]]
    lines += [
        "",
        "## À regarder à l'œil",
        "",
        "- `output/<image>/overlay.png` : rectangles du modèle (trait fin), recalés par OpenCV (épais).",
        "- `output/<image>/site/index.html` : la page générée, à comparer avec la capture.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    use_utf8_output()
    rows = [row for folder in sorted(p.name for p in OUTPUT_DIR.glob("*")) if (row := _row(folder))]
    if not rows:
        print("Aucun résultat : lancez d'abord detect.py (et generate.py)")
        return 1
    REPORT_PATH.write_text(build_report(rows), encoding="utf-8")
    print(f"Rapport écrit : {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
