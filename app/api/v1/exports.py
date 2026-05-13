from __future__ import annotations

import shutil
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from starlette.background import BackgroundTask

from app.api.deps import get_db, require_permission
from app.models.entities import User
from app.schemas.export import ClientExportConfigResponse, ClientExportRequest
from app.services.client_export import export_client_bundle, resolve_client_export_api_base_url
from app.core.config import settings

router = APIRouter(prefix="/export", tags=["export"])


def resolve_request_api_base_url(request: Request) -> str:
    request_base_url = str(request.base_url).rstrip("/")
    root_path = str(request.scope.get("root_path") or "").rstrip("/")
    parts = urlsplit(request_base_url)
    api_path = f"{root_path}/api" if root_path else "/api"
    normalized_path = f"{parts.path.rstrip('/')}{api_path}" if parts.path.rstrip("/") else api_path
    return urlunsplit((parts.scheme, parts.netloc, normalized_path, "", ""))


@router.get("/client/config", response_model=ClientExportConfigResponse, summary="Get client export config")
def get_client_export_config(request: Request, _: User = Depends(require_permission("page:read"))) -> ClientExportConfigResponse:
    return ClientExportConfigResponse(
        api_base_url=resolve_client_export_api_base_url(resolve_request_api_base_url(request)),
        template_dir=settings.export_client_template_dir,
    )


@router.post("/client", summary="Export selected published pages as a UniApp client zip")
def export_client(
    request: Request,
    payload: ClientExportRequest,
    _: User = Depends(require_permission("page:publish")),
    db: Session = Depends(get_db),
) -> FileResponse:
    bundle = export_client_bundle(db, payload.slugs, resolve_request_api_base_url(request))
    return FileResponse(
        path=bundle.archive_path,
        media_type="application/zip",
        filename=bundle.file_name,
        background=BackgroundTask(shutil.rmtree, bundle.temp_dir, ignore_errors=True),
    )
