from __future__ import annotations

import argparse
import configparser
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI_PATH = PROJECT_ROOT / "alembic.ini"


@dataclass(frozen=True)
class SchemaExpectation:
    revision: str
    description: str
    table_name: str
    column_name: str | None = None


EXPECTED_OBJECTS = (
    SchemaExpectation("20260509_0008", "customer service settings table", "cs_settings"),
    SchemaExpectation("20260509_0008", "customer service conversations table", "cs_conversations"),
    SchemaExpectation("20260509_0008", "customer service messages table", "cs_messages"),
    SchemaExpectation("20260509_0009", "product specs table", "product_specs"),
    SchemaExpectation("20260509_0009", "product spec values table", "product_spec_values"),
    SchemaExpectation("20260509_0009", "product skus table", "product_skus"),
    SchemaExpectation("20260509_0009", "product sku values table", "product_sku_values"),
    SchemaExpectation("20260509_0009", "cart items table", "cart_items"),
    SchemaExpectation("20260509_0009", "order item sku_id column", "order_items", "sku_id"),
    SchemaExpectation("20260509_0009", "order item sku_code column", "order_items", "sku_code"),
    SchemaExpectation("20260509_0009", "order item sku_image column", "order_items", "sku_image"),
    SchemaExpectation("20260509_0009", "order item sku_specs column", "order_items", "sku_specs"),
    SchemaExpectation("20260509_0010", "tag library table", "tag_libraries"),
    SchemaExpectation("20260509_0010", "page navigation column", "pages", "navigation"),
    SchemaExpectation("20260509_0011", "seckill sku_id column", "seckills", "sku_id"),
    SchemaExpectation("20260509_0012", "announcements table", "announcements"),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="One-off self-check for Alembic revision drift and missing schema objects."
    )
    parser.add_argument(
        "--database-url",
        help="Database URL. Defaults to DATABASE_URL env var, then alembic.ini sqlalchemy.url.",
    )
    return parser.parse_args()


def resolve_database_url(cli_value: str | None) -> str:
    if cli_value:
        return cli_value
    env_value = os.getenv("DATABASE_URL")
    if env_value:
        return env_value

    parser = configparser.ConfigParser()
    parser.read(ALEMBIC_INI_PATH, encoding="utf-8")
    fallback = parser.get("alembic", "sqlalchemy.url", fallback="").strip()
    if fallback:
        return fallback
    raise RuntimeError("DATABASE_URL is not set and alembic.ini does not define sqlalchemy.url")


def build_revision_order(script: ScriptDirectory) -> dict[str, int]:
    revisions = list(script.walk_revisions())
    revisions.reverse()
    return {revision.revision: index for index, revision in enumerate(revisions)}


def get_current_revisions(engine: Engine) -> list[str]:
    inspector = inspect(engine)
    if not inspector.has_table("alembic_version"):
        return []
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT version_num FROM alembic_version ORDER BY version_num")).scalars().all()
    return list(rows)


def object_exists(engine: Engine, expectation: SchemaExpectation) -> bool:
    inspector = inspect(engine)
    if not inspector.has_table(expectation.table_name):
        return False
    if expectation.column_name is None:
        return True
    return expectation.column_name in {column["name"] for column in inspector.get_columns(expectation.table_name)}


def main() -> int:
    args = parse_args()
    database_url = resolve_database_url(args.database_url)

    alembic_config = Config(str(ALEMBIC_INI_PATH))
    alembic_config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    script = ScriptDirectory.from_config(alembic_config)
    revision_order = build_revision_order(script)
    head_revisions = set(script.get_heads())

    unknown_expected_revisions = sorted({item.revision for item in EXPECTED_OBJECTS if item.revision not in revision_order})
    if unknown_expected_revisions:
        print("ERROR: script expectations reference unknown Alembic revisions:", ", ".join(unknown_expected_revisions))
        return 2

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        current_revisions = get_current_revisions(engine)
        unknown_current = [revision for revision in current_revisions if revision not in revision_order]
        if unknown_current:
            print("ERROR: database contains unknown Alembic revisions:", ", ".join(unknown_current))
            return 2

        applied_rank = max((revision_order[revision] for revision in current_revisions), default=-1)
        expected_missing: list[str] = []
        unexpected_future: list[str] = []

        for expectation in EXPECTED_OBJECTS:
            exists = object_exists(engine, expectation)
            expectation_rank = revision_order[expectation.revision]
            target = f"{expectation.table_name}.{expectation.column_name}" if expectation.column_name else expectation.table_name
            detail = f"{expectation.description} ({target})"
            if expectation_rank <= applied_rank and not exists:
                expected_missing.append(f"- missing after applied revision {expectation.revision}: {detail}")
            if expectation_rank > applied_rank and exists:
                unexpected_future.append(f"- present before applied revision {expectation.revision}: {detail}")

        pending_heads = sorted(head_revisions.difference(current_revisions))
        extra_applied = sorted(set(current_revisions).difference(head_revisions))

        print("Migration Drift Check")
        print(f"- current revisions: {', '.join(current_revisions) if current_revisions else '(none)'}")
        print(f"- alembic heads: {', '.join(sorted(head_revisions))}")

        issues: list[str] = []
        if pending_heads:
            issues.append(f"- database is not at head; pending revisions: {', '.join(pending_heads)}")
        if extra_applied and set(current_revisions) != head_revisions:
            issues.append(f"- applied revisions differ from local heads: {', '.join(extra_applied)}")
        issues.extend(expected_missing)
        issues.extend(unexpected_future)

        if issues:
            print("STATUS: DRIFT DETECTED")
            for issue in issues:
                print(issue)
            print("Suggested next step: inspect the mismatched migration(s) and run alembic upgrade head after repairing drift.")
            return 1

        print("STATUS: OK")
        print("- alembic revision and key schema objects are aligned")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
