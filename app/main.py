import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from sqlalchemy.exc import OperationalError

from app.api.router import api_router
from app.api.v1.customer_service import ws_router as customer_service_ws_router
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import register_middlewares
from app.core.config import settings
from app.db.init_data import seed_after_sale_basics, seed_demo_storefront, seed_rbac
from app.db.base import Base
from app.db.session import SessionLocal, ensure_postgres_database_exists
from app.services.customer_service import start_customer_service_realtime_bridge, stop_customer_service_realtime_bridge
from app.services.object_storage import get_binary_object
from app.services.order_realtime import start_after_sale_realtime_bridge, stop_after_sale_realtime_bridge

configure_logging()
logger = logging.getLogger(__name__)

def run_startup(app: FastAPI) -> None:
    session_factory = getattr(app.state, "testing_session_factory", SessionLocal)
    attempted_create_db = False
    for _ in range(2):
        db = session_factory()
        try:
            Base.metadata.create_all(bind=db.get_bind(), checkfirst=True)
            seed_rbac(db)
            seed_demo_storefront(db)
            seed_after_sale_basics(db)
            db.commit()
            return
        except OperationalError as exc:
            message = str(getattr(exc, "orig", exc))
            if not attempted_create_db and "database" in message and "does not exist" in message:
                attempted_create_db = True
                logger.warning("database not found, creating and retrying: %s", message)
                ensure_postgres_database_exists()
                continue
            logger.exception("startup database operation failed: %s", message)
            raise
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_startup(app)
    start_customer_service_realtime_bridge()
    start_after_sale_realtime_bridge()
    yield
    stop_customer_service_realtime_bridge()
    stop_after_sale_realtime_bridge()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.app_debug,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)
register_middlewares(app)
register_exception_handlers(app)
app.include_router(api_router)
app.include_router(customer_service_ws_router)


@app.get("/healthz", tags=["system"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/uploads/{object_key:path}", tags=["uploads"])
def get_uploaded_object(object_key: str) -> Response:
    try:
        content, content_type = get_binary_object(object_key)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Uploaded object not found") from exc
    return Response(
        content=content,
        media_type=content_type,
        headers={
            "Cross-Origin-Resource-Policy": "cross-origin",
            "Cache-Control": "public, max-age=300",
        },
    )
