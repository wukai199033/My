import re

from sqlalchemy import create_engine
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def ensure_postgres_database_exists() -> None:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "postgresql":
        return
    database = url.database
    if not database or not re.fullmatch(r"[A-Za-z0-9_]+", database):
        return

    maintenance_url = url.set(database="postgres")
    maintenance_engine = create_engine(maintenance_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with maintenance_engine.connect() as conn:
            try:
                conn.execute(text(f'CREATE DATABASE "{database}"'))
            except OperationalError as exc:
                message = str(getattr(exc, "orig", exc))
                if "already exists" not in message:
                    raise
    finally:
        maintenance_engine.dispose()
