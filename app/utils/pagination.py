from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session


def apply_sorting(stmt: Select, model: type, sort_by: str, sort_order: str, allowed_fields: set[str]) -> Select:
    if sort_by not in allowed_fields:
        sort_by = "id"
    sort_column = getattr(model, sort_by)
    return stmt.order_by(sort_column.asc() if sort_order == "asc" else sort_column.desc())


def paginate_query(stmt: Select, db: Session, page: int, page_size: int):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return total, items
