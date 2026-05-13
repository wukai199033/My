import type { PageEntity, SiteRouteBinding } from './api';

function normalizePageSlug(page: Pick<PageEntity, 'slug' | 'published_slug'>) {
  return String(page.published_slug || page.slug || '');
}

export function getEnabledRouteBindings(routeBindings?: SiteRouteBinding[] | null) {
  const slugSet = new Set<string>();
  return (routeBindings || []).filter((binding) => {
    const slug = String(binding.slug || '').trim();
    if (!binding.enabled || !slug || slugSet.has(slug)) {
      return false;
    }
    slugSet.add(slug);
    return true;
  });
}

export function getManagedPublishedPages(pages: PageEntity[], routeBindings?: SiteRouteBinding[] | null) {
  const bindings = getEnabledRouteBindings(routeBindings);
  if (!bindings.length) {
    return pages;
  }
  const bindingOrder = new Map(bindings.map((binding, index) => [binding.slug, index]));
  return pages
    .filter((page) => bindingOrder.has(normalizePageSlug(page)))
    .sort((left, right) => (bindingOrder.get(normalizePageSlug(left)) ?? Number.MAX_SAFE_INTEGER) - (bindingOrder.get(normalizePageSlug(right)) ?? Number.MAX_SAFE_INTEGER));
}

export function getManagedEditablePages(pages: PageEntity[], routeBindings?: SiteRouteBinding[] | null) {
  const bindings = getEnabledRouteBindings(routeBindings);
  if (!bindings.length) {
    return pages;
  }
  const bindingOrder = new Map(bindings.map((binding, index) => [binding.slug, index]));
  const visiblePages = pages.filter((page) => page.status !== 'published' || bindingOrder.has(normalizePageSlug(page)));
  return visiblePages.sort((left, right) => {
    const leftOrder = bindingOrder.get(normalizePageSlug(left));
    const rightOrder = bindingOrder.get(normalizePageSlug(right));
    if (leftOrder !== undefined && rightOrder !== undefined) {
      return leftOrder - rightOrder;
    }
    if (leftOrder !== undefined) {
      return -1;
    }
    if (rightOrder !== undefined) {
      return 1;
    }
    return new Date(right.updated_at || 0).getTime() - new Date(left.updated_at || 0).getTime();
  });
}
