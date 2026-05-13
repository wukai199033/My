from __future__ import annotations

from app.core.config import settings
from app.schemas.asset import AssetAuditDigestResponse, AssetAuditIssue, AssetAuditResponse


def _top_issues(issues: list[AssetAuditIssue], limit: int) -> list[AssetAuditIssue]:
    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    return sorted(issues, key=lambda issue: (severity_rank[issue.severity], issue.asset_type, issue.object_key))[:limit]


def build_asset_audit_digest(
    audit: AssetAuditResponse,
    *,
    severity: str | None = None,
    recipients: list[str] | None = None,
    max_issues: int | None = None,
) -> AssetAuditDigestResponse:
    selected_recipients = recipients or settings.asset_audit_recipients
    issue_limit = max_issues or settings.asset_audit_digest_max_issues
    top_issues = _top_issues(audit.issues, issue_limit)
    title = f"[资产巡检] 共 {len(audit.issues)} 项异常，严重 {audit.summary.missing_object} 项"

    summary_lines = [
        f"生成时间: {audit.generated_at}",
        f"巡检范围: {audit.asset_type or 'all'}",
        f"热点阈值: {audit.hot_threshold}",
        f"异常统计: critical={audit.summary.missing_object}, warning={audit.summary.orphan_in_storage}, info={audit.summary.hot_reference}",
    ]
    if severity:
        summary_lines.append(f"筛选级别: {severity}")
    summary_lines.append(f"通知接收人: {', '.join(selected_recipients) if selected_recipients else 'unassigned'}")
    summary_text = "\n".join(summary_lines)

    report_lines = [
        "# 资产巡检日报",
        "",
        f"- 生成时间: `{audit.generated_at}`",
        f"- 巡检范围: `{audit.asset_type or 'all'}`",
        f"- 热点阈值: `{audit.hot_threshold}`",
        f"- 通知接收人: `{', '.join(selected_recipients) if selected_recipients else 'unassigned'}`",
        f"- 异常统计: `critical={audit.summary.missing_object}` `warning={audit.summary.orphan_in_storage}` `info={audit.summary.hot_reference}`",
        "",
        "## Top Issues",
    ]
    if not top_issues:
        report_lines.append("- 当前无异常")
    else:
        for issue in top_issues:
            report_lines.append(
                f"- [{issue.severity}] {issue.issue_type} | {issue.asset_type} | {issue.object_key} | refs={issue.reference_count} | {issue.detail}"
            )

    return AssetAuditDigestResponse(
        generated_at=audit.generated_at,
        hot_threshold=audit.hot_threshold,
        severity=severity,
        recipients=selected_recipients,
        title=title,
        summary_text=summary_text,
        report_markdown="\n".join(report_lines),
    )
