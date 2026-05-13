from __future__ import annotations

import json

from sqlalchemy import select

from app.core.cache import set_json
from app.db.session import SessionLocal
from app.models.entities import LogisticsCompany
from app.services.after_sale_enterprise import AFTER_SALE_TYPE_CACHE_KEY, refresh_after_sale_type_cache

LOGISTICS_COMPANY_OPTIONS_CACHE_KEY = "logistics:company_options:v1"


def build_logistics_company_cache_payload(db) -> dict[str, list[dict[str, object]]]:
    companies = db.scalars(select(LogisticsCompany).where(LogisticsCompany.enabled.is_(True)).order_by(LogisticsCompany.name.asc())).all()
    return {
        "items": [
            {
                "id": company.id,
                "name": company.name,
                "code": company.code,
                "icon": None,
                "enabled": company.enabled,
            }
            for company in companies
        ]
    }


def main() -> None:
    with SessionLocal() as db:
        after_sale_types = refresh_after_sale_type_cache(db)
        logistics_payload = build_logistics_company_cache_payload(db)
        set_json(LOGISTICS_COMPANY_OPTIONS_CACHE_KEY, logistics_payload, ttl_seconds=3600)

    summary = {
        "after_sale_type_cache_key": AFTER_SALE_TYPE_CACHE_KEY,
        "after_sale_type_count": len(after_sale_types),
        "logistics_company_cache_key": LOGISTICS_COMPANY_OPTIONS_CACHE_KEY,
        "logistics_company_count": len(logistics_payload["items"]),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
