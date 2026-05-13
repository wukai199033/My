from __future__ import annotations

import argparse

from sqlalchemy import select

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import PagePreviewSetting


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed page preview settings")
    parser.add_argument("--h5-base-url", default=None, help="Deployed storefront H5 base url")
    parser.add_argument("--ttl", type=int, default=1800, help="Preview token ttl in seconds")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    Base.metadata.create_all(bind=engine, tables=[PagePreviewSetting.__table__], checkfirst=True)

    with SessionLocal() as db:
        setting = db.scalar(select(PagePreviewSetting).limit(1))
        if setting is None:
            setting = PagePreviewSetting()
            db.add(setting)
        setting.h5_base_url = args.h5_base_url
        setting.preview_token_ttl_seconds = args.ttl
        db.commit()
        print(
            "Page preview settings seeded:",
            {
                "h5_base_url": setting.h5_base_url,
                "preview_token_ttl_seconds": setting.preview_token_ttl_seconds,
            },
        )


if __name__ == "__main__":
    main()
