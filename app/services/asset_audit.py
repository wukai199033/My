from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from app.schemas.asset import (
    AssetAuditGroupBucket,
    AssetAuditGroupedResponse,
    AssetAuditIssue,
    AssetAuditResponse,
    AssetAuditSummary,
    AssetItem,
    AssetType,
)

ASSET_AUDIT_CACHE_KEY = "asset-audit:latest"
ASSET_AUDIT_HISTORY_CACHE_KEY = "asset-audit:history"
ASSET_AUDIT_HISTORY_LIMIT = 20


def build_asset_audit(
    items: list[AssetItem],
    *,
    hot_threshold: int = 3,
    asset_type: AssetType | None = None,
) -> AssetAuditResponse:
    issues: list[AssetAuditIssue] = []
    orphan_count = 0
    missing_count = 0
    hot_count = 0

    for item in items:
        if item.exists_in_storage and not item.is_referenced:
            orphan_count += 1
            issues.append(
                AssetAuditIssue(
                    issue_type="orphan_in_storage",
                    severity="warning",
                    asset_type=item.asset_type,
                    object_key=item.object_key,
                    object_uri=item.object_uri,
                    public_url=item.public_url,
                    reference_count=item.reference_count,
                    detail="Object exists in storage but has no business references",
                    references=item.references,
                    metadata=item.metadata,
                )
            )
        if not item.exists_in_storage and item.is_referenced:
            missing_count += 1
            issues.append(
                AssetAuditIssue(
                    issue_type="missing_object",
                    severity="critical",
                    asset_type=item.asset_type,
                    object_key=item.object_key,
                    object_uri=item.object_uri,
                    public_url=item.public_url,
                    reference_count=item.reference_count,
                    detail="Business reference exists but the storage object is missing",
                    references=item.references,
                    metadata=item.metadata,
                )
            )
        if item.reference_count >= hot_threshold:
            hot_count += 1
            issues.append(
                AssetAuditIssue(
                    issue_type="hot_reference",
                    severity="info",
                    asset_type=item.asset_type,
                    object_key=item.object_key,
                    object_uri=item.object_uri,
                    public_url=item.public_url,
                    reference_count=item.reference_count,
                    detail=f"Asset is referenced {item.reference_count} times, exceeding hot threshold {hot_threshold}",
                    references=item.references,
                    metadata=item.metadata,
                )
            )

    issues.sort(key=lambda issue: (issue.issue_type, issue.asset_type, issue.object_key))
    return AssetAuditResponse(
        generated_at=datetime.now(timezone.utc).isoformat(),
        hot_threshold=hot_threshold,
        asset_type=asset_type,
        summary=AssetAuditSummary(
            total_assets=len(items),
            orphan_in_storage=orphan_count,
            missing_object=missing_count,
            hot_reference=hot_count,
        ),
        issues=issues,
    )


def filter_asset_audit(
    audit: AssetAuditResponse,
    *,
    severity: Literal["critical", "warning", "info"] | None = None,
) -> AssetAuditResponse:
    if severity is None:
        return audit
    filtered_issues = [issue for issue in audit.issues if issue.severity == severity]
    return AssetAuditResponse(
        generated_at=audit.generated_at,
        hot_threshold=audit.hot_threshold,
        asset_type=audit.asset_type,
        summary=AssetAuditSummary(
            total_assets=audit.summary.total_assets,
            orphan_in_storage=sum(1 for issue in filtered_issues if issue.issue_type == "orphan_in_storage"),
            missing_object=sum(1 for issue in filtered_issues if issue.issue_type == "missing_object"),
            hot_reference=sum(1 for issue in filtered_issues if issue.issue_type == "hot_reference"),
        ),
        issues=filtered_issues,
    )


def group_asset_audit(
    audit: AssetAuditResponse,
    *,
    group_by: Literal["business_module", "owner"],
    severity: Literal["critical", "warning", "info"] | None = None,
) -> AssetAuditGroupedResponse:
    filtered = filter_asset_audit(audit, severity=severity)
    grouped: dict[str, dict[str, int]] = {}

    for issue in filtered.issues:
        if group_by == "owner":
            raw_keys = issue.metadata.get("owners") or ["unassigned"]
        else:
            raw_keys = [issue.metadata.get("business_module") or "unknown"]
        for key in raw_keys:
            bucket = grouped.setdefault(
                str(key),
                {"issue_count": 0, "orphan_in_storage": 0, "missing_object": 0, "hot_reference": 0},
            )
            bucket["issue_count"] += 1
            bucket[issue.issue_type] += 1

    groups = [
        AssetAuditGroupBucket(
            key=key,
            issue_count=value["issue_count"],
            orphan_in_storage=value["orphan_in_storage"],
            missing_object=value["missing_object"],
            hot_reference=value["hot_reference"],
        )
        for key, value in sorted(grouped.items(), key=lambda item: item[0])
    ]
    return AssetAuditGroupedResponse(
        generated_at=filtered.generated_at,
        hot_threshold=filtered.hot_threshold,
        asset_type=filtered.asset_type,
        group_by=group_by,
        severity=severity,
        groups=groups,
        total_groups=len(groups),
        total_issues=sum(group.issue_count for group in groups),
    )
