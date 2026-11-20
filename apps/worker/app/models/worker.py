# Fichier généré par `pnpm schema:gen` depuis worker.schema.json. Ne pas modifier.

from __future__ import annotations

from typing import Literal
from pydantic import AnyUrl, BaseModel, ConfigDict, Field
from uuid import UUID


class Component(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    position: int = Field(..., ge=0)
    kind: str = Field(..., max_length=32, min_length=1)
    name: str = Field(
        ...,
        description="Nom du fichier généré (components/<name>.html), en kebab-case.",
        max_length=64,
        pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
    )
    category: str = Field(
        ...,
        description="Catégorie de section de l'IR (voir ir.schema.json, SectionCategory).",
        max_length=32,
        min_length=1,
    )
    imageKey: str = Field(..., max_length=512, min_length=1)


class ComponentManifest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    components: list[Component] = Field(..., max_length=12, min_length=1)


class JobRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    jobId: UUID
    jobType: Literal["detection", "generation"] = Field(..., title="JobType")
    imageKey: str = Field(
        ...,
        description="Clé S3 de l'image source (préfixée par l'identifiant utilisateur).",
        max_length=512,
        min_length=1,
    )
    callbackUrl: AnyUrl = Field(..., description="URL du callback interne de l'application web.")
    manifestKey: str | None = Field(
        None,
        description="Mode composants : clé S3 de la liste ordonnée des images (une par composant). Le worker les assemble en une seule page.",
        max_length=512,
        min_length=1,
    )
    irKey: str | None = Field(
        None,
        description="Clé S3 de l'IR à générer (préfixée par l'identifiant utilisateur). Obligatoire pour un job de génération ; vérifié par le worker.",
        max_length=512,
        min_length=1,
    )


class JobUsage(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    inputTokens: int = Field(..., ge=0)
    outputTokens: int = Field(..., ge=0)
    costUsd: float = Field(..., ge=0.0)


class JobError(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    code: Literal[
        "invalid_image", "image_too_large", "budget_exceeded", "ai_invalid_output", "internal_error"
    ]
    message: str = Field(..., max_length=1000)


class JobCallback(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    jobId: UUID
    event: Literal["progress", "succeeded", "failed"] = Field(..., title="JobEvent")
    eventKey: str = Field(
        ...,
        description="Clé d'idempotence de l'événement, unique par job (ex. progress:download, succeeded).",
        max_length=64,
        pattern="^[a-z]+(:[a-z0-9_-]+)?$",
    )
    step: str | None = Field(None, max_length=64)
    progress: int | None = Field(None, ge=0, le=100)
    resultKey: str | None = Field(
        None,
        description="Clé S3 du résultat (IR JSON pour la détection, ZIP pour la génération).",
        max_length=512,
    )
    promptVersion: str | None = Field(None, max_length=64)
    usage: JobUsage | None = None
    error: JobError | None = None


class WorkerMessages(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    jobRequest: JobRequest | None = None
    jobCallback: JobCallback | None = None
    componentManifest: ComponentManifest | None = None
