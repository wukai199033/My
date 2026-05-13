import type { NavigationLink } from '../types';

type StoreTabItem = {
  label: string;
  icon: string;
  route: string;
  link: NavigationLink;
};

const ROUTE_MAP: Record<string, string> = {
  '/': '/pages/index/index',
  '/category': '/pages/category/index',
  '/goods/list': '/pages/goods/list',
  '/goods/detail': '/pages/goods/detail',
  '/cart': '/pages/cart/index',
  '/user': '/pages/user/index',
  '/user/points': '/pages/user/points',
  '/user/favorites': '/pages/user/favorites',
  '/order/list': '/pages/order/list',
  '/order/checkout': '/pages/order/checkout',
  '/order/detail': '/pages/order/detail',
  '/activity': '/pages/activity/index',
  '/points': '/pages/points/index',
  '/points/detail': '/pages/points/detail',
  '/points/checkout': '/pages/points/checkout',
  '/login': '/pages/login/index',
  '/register': '/pages/register/index',
};

const ROOT_NAV_PATHS = new Set(['/pages/index/index', '/pages/category/index', '/pages/cart/index', '/pages/user/index']);
const AUTH_NAV_PATHS = new Set(['/pages/login/index', '/pages/register/index']);
const PAGE_TITLE_MAP: Record<string, string> = {
  '/pages/index/index': '首页',
  '/pages/category/index': '分类',
  '/pages/goods/list': '商品列表',
  '/pages/goods/detail': '商品详情',
  '/pages/cart/index': '购物车',
  '/pages/user/index': '我的',
  '/pages/user/profile': '个人资料',
  '/pages/user/coupons': '我的优惠券',
  '/pages/user/favorites': '我的收藏',
  '/pages/user/address/index': '收货地址',
  '/pages/user/address/edit': '编辑地址',
  '/pages/order/list': '订单列表',
  '/pages/order/checkout': '订单结算',
  '/pages/order/detail': '订单详情',
  '/pages/points/index': '积分商城',
  '/pages/points/detail': '积分商品详情',
  '/pages/points/checkout': '确认兑换',
  '/pages/user/points': '积分明细',
  '/pages/review/submit': '提交评价',
  '/pages/activity/index': '活动页',
  '/pages/runtime/index': '动态页面',
  '/pages/preview/index': '草稿预览',
  '/pages/login/index': '登录',
  '/pages/register/index': '注册',
  '/pages/user/feedback': '意见反馈',
  '/pages/after-sale/list': '售后列表',
  '/pages/after-sale/detail': '售后详情',
  '/pages/after-sale/apply': '申请售后',
  '/pages/after-sale/return-ship': '退货寄件',
};

export const STORE_TAB_ITEMS: StoreTabItem[] = [
  { label: '首页', icon: 'home', route: '/', link: { type: 'page', value: '/' } },
  { label: '分类', icon: 'app', route: '/category', link: { type: 'page', value: '/category' } },
  { label: '购物车', icon: 'cart', route: '/cart', link: { type: 'page', value: '/cart' } },
  { label: '我的', icon: 'user', route: '/user', link: { type: 'page', value: '/user' } },
];

function normalizePageRoute(route?: string) {
  if (!route) {
    return '/pages/index/index';
  }
  return route.startsWith('/') ? route : `/${route}`;
}

export function normalizeStorePath(rawPath: string) {
  const [pathname, query] = rawPath.split('?');
  const targetPath = ROUTE_MAP[pathname] || pathname;
  return query ? `${targetPath}?${query}` : targetPath;
}

export function sanitizeStoreRedirectPath(rawPath?: string, fallbackPath = '/pages/user/index') {
  const fallback = normalizeStorePath(fallbackPath);
  if (!rawPath) {
    return fallback;
  }
  const target = normalizeStorePath(rawPath);
  const pathname = target.split('?')[0];
  return AUTH_NAV_PATHS.has(pathname) ? fallback : target;
}

export function getCurrentStorePagePath() {
  const pages = getCurrentPages();
  const currentPage = pages[pages.length - 1];
  const route = normalizePageRoute(currentPage?.route);
  const options = ((currentPage as { options?: Record<string, string | string[]> } | undefined)?.options) || {};
  const query = new URLSearchParams();
  Object.entries(options).forEach(([key, value]) => {
    if (Array.isArray(value)) {
      value.forEach((item) => query.append(key, String(item)));
      return;
    }
    if (value !== undefined && value !== null && value !== '') {
      query.append(key, String(value));
    }
  });
  const queryString = query.toString();
  return queryString ? `${route}?${queryString}` : route;
}

export function isStoreRootPath(pathname: string) {
  return ROOT_NAV_PATHS.has(pathname);
}

export function resolveStoreTitle(pathname: string) {
  return PAGE_TITLE_MAP[pathname] || '商城';
}

export function resolveStoreTabIndex(pathname: string) {
  if (pathname === '/pages/category/index') {
    return 1;
  }
  if (pathname === '/pages/cart/index') {
    return 2;
  }
  if (
    pathname === '/pages/user/index'
    || pathname.startsWith('/pages/user/')
    || pathname.startsWith('/pages/points/')
    || pathname.startsWith('/pages/order/')
    || pathname.startsWith('/pages/after-sale/')
    || pathname === '/pages/login/index'
    || pathname === '/pages/register/index'
    || pathname === '/pages/review/submit'
  ) {
    return 3;
  }
  return 0;
}

export function buildStoreLoginUrl(options?: { redirectPath?: string; fallbackPath?: string }) {
  const redirect = sanitizeStoreRedirectPath(options?.redirectPath || getCurrentStorePagePath(), options?.fallbackPath);
  return `/pages/login/index?redirect=${encodeURIComponent(redirect)}`;
}

export function navigateToLogin(options?: { replace?: boolean; redirectPath?: string; fallbackPath?: string }) {
  const currentPath = getCurrentStorePagePath();
  const currentPathname = currentPath.split('?')[0];
  if (currentPathname === '/pages/login/index') {
    return;
  }
  const loginUrl = buildStoreLoginUrl(options);
  if (options?.replace || currentPathname === '/pages/register/index') {
    uni.redirectTo({ url: loginUrl });
    return;
  }
  uni.navigateTo({ url: loginUrl });
}

export function openStorePath(rawPath: string, options?: { replace?: boolean }) {
  const target = normalizeStorePath(rawPath);
  if (target === getCurrentStorePagePath()) {
    return;
  }
  const pathname = target.split('?')[0];
  if (ROOT_NAV_PATHS.has(pathname)) {
    // The storefront uses a custom bottom navigation instead of native tabBar.
    // On H5, switchTab is a no-op without pages.json tabBar config, so root pages
    // must use reLaunch to guarantee navigation works in runtime and E2E.
    uni.reLaunch({ url: target });
    return;
  }
  if (options?.replace) {
    uni.redirectTo({ url: target });
    return;
  }
  uni.navigateTo({ url: target });
}

export function navigateByLink(link?: NavigationLink | null) {
  if (!link?.value) {
    return;
  }
  if (link.type === 'page') {
    openStorePath(link.value);
    return;
  }
  if (link.type === 'phone') {
    uni.makePhoneCall({ phoneNumber: link.value });
    return;
  }
  if (link.type === 'url') {
    uni.setClipboardData({ data: link.value });
    uni.showToast({ title: '链接已复制', icon: 'none' });
    return;
  }
  uni.showToast({ title: '暂不支持的跳转类型', icon: 'none' });
}

export function openProductDetail(productId: number) {
  openStorePath(`/goods/detail?id=${productId}`);
}
