"""Interface unique vers le modèle de vision, quel que soit le fournisseur.

Le pipeline (detect.py, generate.py) ne connaît que ces classes : changer de fournisseur
se fait dans le .env (AI_PROVIDER), sans toucher au code.
"""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Task = Literal["detect", "analyze", "generate"]
# Format des coordonnées que le modèle sait le mieux produire.
CoordinateSpace = Literal["pixels", "per_mille"]


@dataclass(frozen=True)
class ImageInput:
    data: bytes
    mime_type: str
    width: int
    height: int


@dataclass(frozen=True)
class VisionRequest:
    task: Task
    system: str
    prompt: str
    images: list[ImageInput]
    schema: dict[str, Any]
    # Informations utiles au fournisseur simulé (« fake ») pour produire une réponse valide.
    context: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0


@dataclass(frozen=True)
class VisionResult:
    text: str
    usage: Usage
    model: str


class VisionProvider(Protocol):
    name: str
    model: str
    coordinate_space: CoordinateSpace
    # Taille maximale d'image utile : au-delà, le fournisseur réduit l'image de toute façon.
    max_long_edge: int
    max_pixels: int

    def complete(self, request: VisionRequest) -> VisionResult: ...


class ProviderError(Exception):
    """Erreur du fournisseur (clé manquante, quota, refus) avec un message en français."""
