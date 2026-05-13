export function getCurrentPageQuery(): Record<string, string | undefined> {
  const pages = getCurrentPages();
  const current = pages[pages.length - 1] as { options?: Record<string, string> } | undefined;
  return current?.options || {};
}

export function resolveCurrentProductId(explicitProductId?: number | null) {
  if (explicitProductId && explicitProductId > 0) {
    return explicitProductId;
  }
  const query = getCurrentPageQuery();
  const candidate = Number(query.product_id || query.id || 0);
  return candidate > 0 ? candidate : null;
}

export function resolveDynamicTargetId(explicitTargetId?: number | null) {
  if (explicitTargetId && explicitTargetId > 0) {
    return explicitTargetId;
  }
  const query = getCurrentPageQuery();
  const candidate = Number(query.review_id || query.target_id || 0);
  return candidate > 0 ? candidate : null;
}
