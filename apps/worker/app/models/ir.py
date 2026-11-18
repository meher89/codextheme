# Fichier généré par `pnpm schema:gen` depuis ir.schema.json. Ne pas modifier.

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, RootModel
from typing import Literal


class BoundingBox(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    x: int = Field(..., ge=0)
    y: int = Field(..., ge=0)
    width: int = Field(..., ge=1)
    height: int = Field(..., ge=1)


class ImageInfo(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    width: int = Field(..., ge=1, le=1920)
    height: int = Field(..., ge=1, le=6000)
    originalWidth: int = Field(..., ge=1)
    originalHeight: int = Field(..., ge=1)


class Element(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    type: Literal[
        "logo",
        "menu",
        "link",
        "button",
        "image",
        "icon",
        "heading",
        "text",
        "price",
        "input",
        "form",
        "list",
        "other",
    ] = Field(..., title="ElementType")
    bbox: BoundingBox | None = None
    text: str | None = Field(
        None, description="Texte visible, si l'élément en contient.", max_length=2000
    )
    label: str | None = Field(
        None,
        description="Description courte, utile pour le texte alternatif ou ARIA.",
        max_length=200,
    )


class Section(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    id: str = Field(
        ...,
        description="Identifiant stable de la section dans le document.",
        pattern="^[a-z0-9-]{1,64}$",
    )
    name: str = Field(
        ...,
        description="Nom en kebab-case, utilisé pour les fichiers générés (components/<name>.html).",
        max_length=64,
        pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
    )
    category: Literal[
        "header",
        "footer",
        "sidebar",
        "breadcrumb",
        "hero",
        "banner",
        "product-card",
        "product-list",
        "product-details",
        "product-gallery",
        "cart",
        "modal",
        "form",
        "button",
        "auth",
        "custom",
    ] = Field(
        ...,
        description="Catégorie d'une section. Prioritaires dans le MVP : header, footer, hero, product-card, product-list, cart, modal.",
        title="SectionCategory",
    )
    bbox: BoundingBox
    confidence: float = Field(..., ge=0.0, le=1.0)
    source: Literal["ai", "user"] = Field(
        ...,
        description="Origine de la zone : détectée par l'IA ou dessinée / modifiée par l'utilisateur.",
        title="SectionSource",
    )
    children: list[Element] = Field(..., max_length=200)


class FontWeight(RootModel[int]):
    root: int = Field(..., ge=100, le=900, title="FontWeight")


class ColorToken(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    name: str = Field(
        ...,
        description="Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).",
        max_length=64,
        pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
        title="TokenName",
    )
    value: str = Field(
        ...,
        description="Couleur hexadécimale (#rrggbb ou #rrggbbaa).",
        pattern="^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$",
    )


class FontToken(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    name: str = Field(
        ...,
        description="Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).",
        max_length=64,
        pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
        title="TokenName",
    )
    family: str = Field(..., max_length=200, min_length=1)
    weights: list[FontWeight] | None = Field(None, max_length=9)


class SizeToken(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    name: str = Field(
        ...,
        description="Nom de variable CSS sans le préfixe --, en kebab-case (ex. color-primary).",
        max_length=64,
        pattern="^[a-z][a-z0-9]*(-[a-z0-9]+)*$",
        title="TokenName",
    )
    value: float = Field(..., ge=0.0, le=1000.0)


class DesignTokens(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    colors: list[ColorToken] = Field(..., max_length=64)
    fonts: list[FontToken] = Field(..., max_length=8)
    fontSizes: list[SizeToken] = Field(..., max_length=32)
    spacings: list[SizeToken] = Field(..., max_length=32)
    radii: list[SizeToken] = Field(..., max_length=16)


class IrDocument(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
    )
    irVersion: Literal["0.1.0"] = Field(
        ...,
        description="Version du format. Tout changement de schéma impose une migration.",
    )
    image: ImageInfo
    designTokens: DesignTokens
    sections: list[Section] = Field(..., max_length=100)
