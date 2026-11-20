"""Clés S3. Toutes commencent par users/<id utilisateur>/ (isolation des données).

Le worker n'accepte que des images au format produit par l'application web, et range ses
résultats dans le même dossier projet : il ne peut donc jamais écrire chez un autre utilisateur.
"""

import re
from uuid import UUID

COMPOSITE_FILENAME = "composite.png"

# Images produites par le web (capture « source », images de composants « images/<n> ») et par le
# worker (« composite.png », image assemblée du mode composants).
_SOURCE_KEY = re.compile(
    r"^(?P<project_dir>users/[A-Za-z0-9_-]{1,128}/projects/[0-9a-f-]{36})/"
    r"(source\.(png|jpg|webp)|images/\d{1,2}\.(png|jpg|webp)|composite\.png)$"
)


class InvalidKeyError(ValueError):
    pass


def project_dir(image_key: str) -> str:
    match = _SOURCE_KEY.match(image_key)
    if not match:
        raise InvalidKeyError(image_key)
    return match["project_dir"]


def result_key(image_key: str, job_id: UUID, filename: str) -> str:
    return f"{project_dir(image_key)}/jobs/{job_id}/{filename}"


def composite_key(image_key: str) -> str:
    """Mode composants : image assemblée, rangée à la racine du dossier projet."""
    return f"{project_dir(image_key)}/{COMPOSITE_FILENAME}"


def is_composite(image_key: str) -> bool:
    return image_key.endswith(f"/{COMPOSITE_FILENAME}")
