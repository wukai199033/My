from __future__ import annotations

from pydantic import BaseModel, Field


class ClientExportRequest(BaseModel):
    slugs: list[str] = Field(default_factory=list, description="Selected published page slugs. Empty means export all published pages.")


class ClientExportConfigResponse(BaseModel):
    api_base_url: str
    template_dir: str
