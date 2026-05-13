from __future__ import annotations

from pydantic import BaseModel, Field


class RegionNodeResponse(BaseModel):
    code: str = Field(min_length=6, max_length=6)
    name: str = Field(min_length=1, max_length=100)
    children: list["RegionNodeResponse"] = Field(default_factory=list)


RegionNodeResponse.model_rebuild()
