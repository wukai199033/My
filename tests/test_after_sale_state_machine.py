from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.services.after_sale_enterprise import validate_flow_transition


@pytest.mark.parametrize(
    ("current_status", "target_status"),
    [
        (0, 0),
        (0, 1),
        (0, 2),
        (0, 5),
        (1, 1),
        (1, 2),
        (1, 3),
        (1, 4),
        (1, 5),
        (2, 2),
        (2, 3),
        (2, 5),
        (3, 3),
        (3, 4),
        (3, 5),
        (4, 4),
        (5, 5),
    ],
)
def test_validate_flow_transition_allows_legal_edges(current_status: int, target_status: int) -> None:
    validate_flow_transition(current_status, target_status)


@pytest.mark.parametrize(
    ("current_status", "target_status"),
    [
        (0, 3),
        (0, 4),
        (1, 0),
        (2, 0),
        (2, 1),
        (2, 4),
        (3, 0),
        (3, 1),
        (3, 2),
        (4, 0),
        (4, 3),
        (5, 0),
        (5, 4),
    ],
)
def test_validate_flow_transition_rejects_illegal_edges(current_status: int, target_status: int) -> None:
    with pytest.raises(HTTPException) as exc_info:
        validate_flow_transition(current_status, target_status)

    assert exc_info.value.status_code == 409
    assert f"{current_status} -> {target_status}" in str(exc_info.value.detail)
