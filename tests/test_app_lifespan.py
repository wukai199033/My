from __future__ import annotations

from sqlalchemy import select

from app.main import app
from app.models.entities import Page, Role


def test_lifespan_runs_startup_seed(client) -> None:
    del client
    session_factory = app.state.testing_session_factory
    with session_factory() as db:
        admin_role = db.scalar(select(Role).where(Role.code == "admin"))
        assert admin_role is not None

        seeded_pages = db.scalars(select(Page).where(Page.slug.in_(("home", "category", "activity")))).all()
        assert {page.slug for page in seeded_pages} == {"home", "category", "activity"}
