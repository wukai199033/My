from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.core.cache import get_json, set_json

REGION_CACHE_KEY = "regions:tree:v2023"
REGION_CACHE_TTL_SECONDS = 24 * 60 * 60
REGION_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "regions_2023.json"
REGION_FIELD_NAMES = ("province_code", "city_code", "district_code", "province", "city", "district")


@dataclass(frozen=True)
class ResolvedRegion:
    province_code: str
    city_code: str
    district_code: str
    province: str
    city: str
    district: str


def _load_region_tree_from_disk() -> list[dict[str, Any]]:
    return json.loads(REGION_DATA_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def get_region_tree() -> list[dict[str, Any]]:
    cached = get_json(REGION_CACHE_KEY)
    if isinstance(cached, list) and cached:
        return cached
    tree = _load_region_tree_from_disk()
    set_json(REGION_CACHE_KEY, tree, ttl_seconds=REGION_CACHE_TTL_SECONDS)
    return tree


@lru_cache(maxsize=1)
def _build_region_indexes() -> tuple[dict[str, ResolvedRegion], dict[tuple[str, str, str], ResolvedRegion]]:
    code_index: dict[str, ResolvedRegion] = {}
    name_index: dict[tuple[str, str, str], ResolvedRegion] = {}
    for province in get_region_tree():
        province_code = str(province["code"])
        province_name = str(province["name"])
        for city in province.get("children") or []:
            city_code = str(city["code"])
            city_name = str(city["name"])
            for district in city.get("children") or []:
                resolved = ResolvedRegion(
                    province_code=province_code,
                    city_code=city_code,
                    district_code=str(district["code"]),
                    province=province_name,
                    city=city_name,
                    district=str(district["name"]),
                )
                code_index[resolved.district_code] = resolved
                name_index[(resolved.province, resolved.city, resolved.district)] = resolved
    return code_index, name_index


def has_region_fields(values: dict[str, Any]) -> bool:
    return any(key in values for key in REGION_FIELD_NAMES)


def resolve_region_selection(
    *,
    province_code: str | None = None,
    city_code: str | None = None,
    district_code: str | None = None,
    province: str | None = None,
    city: str | None = None,
    district: str | None = None,
) -> ResolvedRegion:
    code_index, name_index = _build_region_indexes()

    if province_code and city_code and district_code:
        resolved = code_index.get(district_code)
        if resolved is None or resolved.province_code != province_code or resolved.city_code != city_code:
            raise HTTPException(status_code=400, detail="请选择有效的省市区编码")
        if province and province != resolved.province:
            raise HTTPException(status_code=400, detail="省份名称与编码不匹配")
        if city and city != resolved.city:
            raise HTTPException(status_code=400, detail="城市名称与编码不匹配")
        if district and district != resolved.district:
            raise HTTPException(status_code=400, detail="区县名称与编码不匹配")
        return resolved

    if province and city and district:
        resolved = name_index.get((province, city, district))
        if resolved is None:
            raise HTTPException(status_code=400, detail="请选择有效的省市区")
        return resolved

    raise HTTPException(status_code=400, detail="请选择完整地区")


def canonicalize_region_fields(values: dict[str, Any]) -> dict[str, Any]:
    resolved = resolve_region_selection(
        province_code=values.get("province_code"),
        city_code=values.get("city_code"),
        district_code=values.get("district_code"),
        province=values.get("province"),
        city=values.get("city"),
        district=values.get("district"),
    )
    normalized = dict(values)
    normalized.update(
        {
            "province_code": resolved.province_code,
            "city_code": resolved.city_code,
            "district_code": resolved.district_code,
            "province": resolved.province,
            "city": resolved.city,
            "district": resolved.district,
        }
    )
    return normalized


def merge_region_fields(current_values: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    if not has_region_fields(updates):
        return updates
    merged = dict(current_values)
    merged.update(updates)
    normalized = canonicalize_region_fields(merged)
    result = dict(updates)
    for key in REGION_FIELD_NAMES:
        result[key] = normalized[key]
    return result
