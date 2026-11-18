"""Clés S3. Toutes commencent par users/<id utilisateur>/ (isolation des données).

Le worker n'accepte que des images au format produit par l'application web, et range ses
résultats dans le même dossier projet : il ne peut donc jamais écrire chez un autre utilisateur.
"""

import re
from uuid import UUID

_SOURCE_KEY = re.compile(
    r"^(?P<project_dir>users/[A-Za-z0-9_-]{1,128}/projects/[0-9a-f-]{36})/source\.(png|jpg|webp)$"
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
