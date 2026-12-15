# Shared strict schema types for presentations, themes and generated figures.
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Color = Annotated[str, StringConstraints(pattern=r'^#[0-9a-fA-F]{6}$')]
NonEmpty = Annotated[str, StringConstraints(min_length=1)]
Locale = Annotated[str, StringConstraints(pattern=r'^[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*$')]
Localized = Annotated[dict[Locale, NonEmpty], Field(min_length=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
