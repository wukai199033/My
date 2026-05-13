from __future__ import annotations

import argparse
import os
import secrets
import string
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI_PATH = PROJECT_ROOT / "alembic.ini"
REQUIRED_TABLES = ("alembic_version", "form_submissions", "favorite_items")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a temporary empty PostgreSQL database, run 'alembic upgrade head', verify key tables, then drop the database."
    )
    parser.add_argument(
        "--database-url",
        help="Target PostgreSQL database URL. Defaults to DATABASE_URL env var.",
    )
    parser.add_argument(
        "--admin-url",
        help="Administrative PostgreSQL URL used to create/drop the temporary database. Defaults to the same server with database=postgres.",
    )
    parser.add_argument(
        "--keep-db-on-failure",
        action="store_true",
        help="Keep the temporary database when verification fails for debugging.",
    )
    return parser.parse_args()


def require_database_url(cli_value: str | None) -> str:
    database_url = cli_value or os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required. Pass --database-url or export DATABASE_URL first.")
    return database_url


def validate_postgres_url(raw_url: str) -> URL:
    url = make_url(raw_url)
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError(f"Only PostgreSQL is supported, got: {url.drivername}")
    if not url.database:
        raise RuntimeError("Database name is missing in DATABASE_URL.")
    return url


def derive_admin_url(database_url: URL, admin_url: str | None) -> URL:
    if admin_url:
        return validate_postgres_url(admin_url)
    return database_url.set(database="postgres")


def generate_temp_db_name() -> str:
    alphabet = string.ascii_lowercase + string.digits
    suffix = "".join(secrets.choice(alphabet) for _ in range(8))
    return f"alembic_verify_{suffix}"


def render_url(url: URL) -> str:
    return url.render_as_string(hide_password=False)


def get_single_head_revision() -> str:
    alembic_config = Config(str(ALEMBIC_INI_PATH))
    alembic_config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    script = ScriptDirectory.from_config(alembic_config)
    heads = script.get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"Expected exactly one Alembic head, found {len(heads)}: {', '.join(heads)}")
    return heads[0]


def run_alembic_upgrade(temp_database_url: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = temp_database_url
    command = [sys.executable, "-m", "alembic", "upgrade", "head"]
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise RuntimeError(f"Alembic upgrade failed with exit code {result.returncode}")


def verify_upgraded_database(temp_database_url: str, expected_head: str) -> None:
    engine = create_engine(temp_database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        missing_tables = [table_name for table_name in REQUIRED_TABLES if not inspector.has_table(table_name)]
        if missing_tables:
            raise RuntimeError(f"Missing expected tables after upgrade: {', '.join(missing_tables)}")

        with engine.connect() as connection:
            applied_revisions = connection.execute(text("SELECT version_num FROM alembic_version ORDER BY version_num")).scalars().all()
        if applied_revisions != [expected_head]:
            raise RuntimeError(
                "Unexpected alembic_version contents after upgrade: "
                f"{', '.join(applied_revisions) if applied_revisions else '(none)'}"
            )
    finally:
        engine.dispose()


def create_database(admin_database_url: str, database_name: str) -> None:
    engine = create_engine(admin_database_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    finally:
        engine.dispose()


def drop_database(admin_database_url: str, database_name: str) -> None:
    engine = create_engine(admin_database_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(
                text(
                    """
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = :database_name
                      AND pid <> pg_backend_pid()
                    """
                ),
                {"database_name": database_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
    finally:
        engine.dispose()


def main() -> int:
    args = parse_args()
    base_url = validate_postgres_url(require_database_url(args.database_url))
    admin_url = derive_admin_url(base_url, args.admin_url)
    expected_head = get_single_head_revision()
    temp_db_name = generate_temp_db_name()
    temp_db_url = render_url(base_url.set(database=temp_db_name))

    print("Empty DB Upgrade Verification")
    print(f"- base database: {base_url.database}")
    print(f"- temp database: {temp_db_name}")
    print(f"- expected head: {expected_head}")

    create_database(render_url(admin_url), temp_db_name)
    print("- created temporary database")

    should_drop_database = True
    try:
        run_alembic_upgrade(temp_db_url)
        print("- alembic upgrade head succeeded")

        verify_upgraded_database(temp_db_url, expected_head)
        print(f"- verified tables: {', '.join(REQUIRED_TABLES)}")
        print("- verified alembic_version matches single head")
        print("STATUS: OK")
        return 0
    except Exception as exc:
        print(f"STATUS: FAILED - {exc}", file=sys.stderr)
        if args.keep_db_on_failure:
            should_drop_database = False
            print(f"- keeping temporary database for debugging: {temp_db_name}", file=sys.stderr)
        return 1
    finally:
        if should_drop_database:
            drop_database(render_url(admin_url), temp_db_name)
            print("- dropped temporary database")


if __name__ == "__main__":
    sys.exit(main())
